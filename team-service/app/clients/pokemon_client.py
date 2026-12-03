from __future__ import annotations

import logging
from typing import Protocol
from urllib.parse import quote

import httpx
from pydantic import ValidationError

from app.schemas.pokemon import PokemonData, TypeData, TypeListData

logger = logging.getLogger(__name__)


class PokemonClientError(Exception):
    """Base error for pokemon-service client failures."""


class PokemonNotFoundError(PokemonClientError):
    """Raised when the requested resource is not found in pokemon-service."""


class PokemonServiceBadGatewayError(PokemonClientError):
    """Raised when pokemon-service returns 502 or an invalid payload."""


class PokemonServiceUnavailableError(PokemonClientError):
    """Raised when pokemon-service is unreachable, times out, or returns 503/5xx."""


class PokemonClientProtocol(Protocol):
    def get_pokemon(self, identifier: str | int) -> PokemonData: ...

    def list_types(self) -> TypeListData: ...

    def get_type(self, type_name: str) -> TypeData: ...


class PokemonClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 3.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(
            base_url=self._base_url,
            timeout=httpx.Timeout(self._timeout),
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _request_json(self, path: str) -> dict:
        try:
            response = self._client.get(path)
        except httpx.TimeoutException as exc:
            logger.warning("Timeout calling pokemon-service path=%s", path)
            raise PokemonServiceUnavailableError(
                "Timed out while communicating with pokemon-service"
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("Connection error calling pokemon-service path=%s: %s", path, exc)
            raise PokemonServiceUnavailableError(
                "Could not connect to pokemon-service"
            ) from exc

        if response.status_code == 404:
            raise PokemonNotFoundError(f"Resource not found in pokemon-service: {path}")

        if response.status_code == 502:
            logger.error("pokemon-service returned 502 for path=%s", path)
            raise PokemonServiceBadGatewayError("Upstream error from pokemon-service")

        if response.status_code >= 500:
            logger.error(
                "pokemon-service returned %s for path=%s",
                response.status_code,
                path,
            )
            raise PokemonServiceUnavailableError("pokemon-service is temporarily unavailable")

        if response.status_code != 200:
            logger.error(
                "Unexpected status %s from pokemon-service for path=%s",
                response.status_code,
                path,
            )
            raise PokemonServiceBadGatewayError(
                f"Unexpected response status {response.status_code} from pokemon-service"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            logger.error("Invalid JSON from pokemon-service for path=%s", path)
            raise PokemonServiceBadGatewayError(
                "Invalid JSON response from pokemon-service"
            ) from exc

        if not isinstance(payload, dict):
            raise PokemonServiceBadGatewayError("Unexpected payload structure from pokemon-service")

        return payload

    def get_pokemon(self, identifier: str | int) -> PokemonData:
        encoded = quote(str(identifier).strip().lower(), safe="")
        payload = self._request_json(f"/api/pokemon/{encoded}")
        try:
            return PokemonData.model_validate(payload)
        except ValidationError as exc:
            logger.error("Schema validation failed for pokemon=%s: %s", identifier, exc)
            raise PokemonServiceBadGatewayError(
                "Invalid Pokemon payload returned by pokemon-service"
            ) from exc

    def list_types(self) -> TypeListData:
        payload = self._request_json("/api/types")
        try:
            return TypeListData.model_validate(payload)
        except ValidationError as exc:
            logger.error("Schema validation failed for types list: %s", exc)
            raise PokemonServiceBadGatewayError(
                "Invalid Type list payload returned by pokemon-service"
            ) from exc

    def get_type(self, type_name: str) -> TypeData:
        encoded = quote(type_name.strip().lower(), safe="")
        payload = self._request_json(f"/api/types/{encoded}")
        try:
            return TypeData.model_validate(payload)
        except ValidationError as exc:
            logger.error("Schema validation failed for type=%s: %s", type_name, exc)
            raise PokemonServiceBadGatewayError(
                "Invalid Type payload returned by pokemon-service"
            ) from exc
