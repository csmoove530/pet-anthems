"""
Suno AI music generation client using x402 protocol.

This client handles payments via USDC on Base network using the x402 protocol
for seamless AI music generation.
"""

import os
import json
import asyncio
import aiohttp
from typing import Optional
from dataclasses import dataclass
from eth_account import Account
from eth_account.messages import encode_typed_data


class SunoError(Exception):
    """Suno API error."""
    pass


@dataclass
class GenerationResult:
    """Result of a music generation."""
    generation_id: str
    title: str
    audio_url: str
    track_url: str


class SunoClient:
    """
    Client for generating music via Suno AI using x402 protocol.

    Requires:
    - WALLET_PRIVATE_KEY: Ethereum private key for signing x402 payments
    - The wallet must have USDC on Base network

    Each generation costs approximately $0.20 in USDC.
    """

    # x402 music generation endpoint
    SUNO_X402_ENDPOINT = "https://jr-studio-api.fly.dev/generate/music"

    # Base network USDC contract
    USDC_CONTRACT = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
    BASE_CHAIN_ID = 8453

    def __init__(self, private_key: Optional[str] = None):
        """
        Initialize the Suno client.

        Args:
            private_key: Ethereum private key. Defaults to WALLET_PRIVATE_KEY env var.
        """
        self.private_key = private_key or os.environ.get("WALLET_PRIVATE_KEY")
        if not self.private_key:
            raise SunoError(
                "WALLET_PRIVATE_KEY environment variable is required for x402 payments"
            )

        # Create account from private key
        if not self.private_key.startswith("0x"):
            self.private_key = f"0x{self.private_key}"
        self.account = Account.from_key(self.private_key)
        self.address = self.account.address

    async def generate(
        self,
        prompt: str,
        instrumental: bool = False,
        model: str = "suno-v4",
    ) -> dict:
        """
        Generate music from a text prompt.

        Args:
            prompt: Description of the music to generate
            instrumental: If True, generate without vocals
            model: Suno model version (default: suno-v4)

        Returns:
            dict with keys: generation_id, title, audio_url, track_url
        """
        async with aiohttp.ClientSession() as session:
            # Step 1: Make initial request to get payment requirements
            payload = {
                "prompt": prompt,
                "instrumental": instrumental,
                "model": model,
            }

            async with session.post(
                self.SUNO_X402_ENDPOINT,
                json=payload,
            ) as response:
                if response.status == 402:
                    # Need to pay - parse x402 challenge
                    payment_info = await self._parse_402_response(response)

                    # Sign and create payment header
                    payment_header = await self._sign_payment(payment_info)

                    # Retry with payment
                    async with session.post(
                        self.SUNO_X402_ENDPOINT,
                        json=payload,
                        headers={"X-PAYMENT": payment_header},
                    ) as paid_response:
                        if paid_response.status != 200:
                            error_text = await paid_response.text()
                            raise SunoError(f"Payment failed: {error_text}")

                        result = await paid_response.json()
                        return self._parse_result(result)

                elif response.status == 200:
                    # No payment needed (rare)
                    result = await response.json()
                    return self._parse_result(result)

                else:
                    error_text = await response.text()
                    raise SunoError(f"API error {response.status}: {error_text}")

    async def _parse_402_response(self, response: aiohttp.ClientResponse) -> dict:
        """Parse x402 payment requirements from 402 response."""
        # Check for x402 headers
        payment_required = response.headers.get("X-PAYMENT-REQUIRED")

        if payment_required:
            # Parse the JSON payment info
            return json.loads(payment_required)

        # Try response body
        try:
            body = await response.json()
            if "accepts" in body:
                return body
            if "paymentRequirements" in body:
                return body["paymentRequirements"]
        except:
            pass

        raise SunoError("Could not parse x402 payment requirements")

    async def _sign_payment(self, payment_info: dict) -> str:
        """Sign an x402 payment authorization."""
        # Extract payment details
        accepts = payment_info.get("accepts", [payment_info])
        if isinstance(accepts, list) and len(accepts) > 0:
            payment = accepts[0]
        else:
            payment = accepts

        amount = int(payment.get("maxAmountRequired", payment.get("amount", "200000")))
        recipient = payment.get("payTo", payment.get("recipient"))
        nonce = payment.get("nonce", os.urandom(32).hex())

        # EIP-3009 transferWithAuthorization typed data
        domain = {
            "name": "USD Coin",
            "version": "2",
            "chainId": self.BASE_CHAIN_ID,
            "verifyingContract": self.USDC_CONTRACT,
        }

        types = {
            "TransferWithAuthorization": [
                {"name": "from", "type": "address"},
                {"name": "to", "type": "address"},
                {"name": "value", "type": "uint256"},
                {"name": "validAfter", "type": "uint256"},
                {"name": "validBefore", "type": "uint256"},
                {"name": "nonce", "type": "bytes32"},
            ],
        }

        # Valid for 1 hour
        import time
        valid_after = 0
        valid_before = int(time.time()) + 3600

        # Ensure nonce is bytes32
        if isinstance(nonce, str):
            if nonce.startswith("0x"):
                nonce_bytes = bytes.fromhex(nonce[2:])
            else:
                nonce_bytes = bytes.fromhex(nonce)
            # Pad to 32 bytes
            nonce_bytes = nonce_bytes.rjust(32, b'\x00')
        else:
            nonce_bytes = nonce

        message = {
            "from": self.address,
            "to": recipient,
            "value": amount,
            "validAfter": valid_after,
            "validBefore": valid_before,
            "nonce": f"0x{nonce_bytes.hex()}",
        }

        # Sign the typed data
        full_message = {
            "types": types,
            "primaryType": "TransferWithAuthorization",
            "domain": domain,
            "message": message,
        }

        encoded = encode_typed_data(full_message=full_message)
        signed = self.account.sign_message(encoded)

        # Build x402 payment payload
        payment_payload = {
            "x402Version": 1,
            "scheme": "exact",
            "network": "base",
            "payload": {
                "signature": signed.signature.hex(),
                "authorization": {
                    "from": self.address,
                    "to": recipient,
                    "value": str(amount),
                    "validAfter": str(valid_after),
                    "validBefore": str(valid_before),
                    "nonce": f"0x{nonce_bytes.hex()}",
                },
            },
        }

        # Base64url encode the payment
        import base64
        payment_json = json.dumps(payment_payload, separators=(",", ":"))
        payment_b64 = base64.urlsafe_b64encode(payment_json.encode()).decode().rstrip("=")

        return payment_b64

    def _parse_result(self, result: dict) -> dict:
        """Parse the generation result."""
        # Handle various response formats
        if "audio_url" in result:
            return {
                "generation_id": result.get("generation_id", result.get("id", "")),
                "title": result.get("title", "Pet Anthem"),
                "audio_url": result["audio_url"],
                "track_url": result.get("track_url", result.get("track", "")),
            }

        if "data" in result:
            data = result["data"]
            return {
                "generation_id": data.get("generation_id", data.get("id", "")),
                "title": data.get("title", "Pet Anthem"),
                "audio_url": data.get("audio_url", data.get("audio", "")),
                "track_url": data.get("track_url", data.get("track", "")),
            }

        # Try to find audio URL somewhere in the response
        audio_url = (
            result.get("url") or
            result.get("audio") or
            result.get("output", {}).get("audio_url")
        )

        if audio_url:
            return {
                "generation_id": result.get("id", ""),
                "title": result.get("title", "Pet Anthem"),
                "audio_url": audio_url,
                "track_url": "",
            }

        raise SunoError(f"Could not parse generation result: {result}")


# Simple test
if __name__ == "__main__":
    async def test():
        client = SunoClient()
        print(f"Wallet address: {client.address}")

        result = await client.generate(
            "Upbeat pop anthem for a happy golden retriever named Buddy"
        )
        print(f"Generated: {result}")

    asyncio.run(test())
