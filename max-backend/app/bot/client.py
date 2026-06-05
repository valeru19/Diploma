import json
from pathlib import Path
from typing import Any

import httpx


def build_max_attachment_payload(
    *,
    max_upload_type: str,
    slot: dict[str, Any],
    upload_result: dict[str, Any],
) -> dict[str, Any]:
    """
    Собирает attachment для POST /messages по контракту MAX.

    image/file — payload = полный JSON ответа multipart upload (photos, fileId, token…).
    video/audio — payload = { "token": "…" } из slot или upload.
    """
    if max_upload_type in ("video", "audio"):
        token = upload_result.get("token") or slot.get("token")
        if isinstance(token, str):
            return {"type": max_upload_type, "payload": {"token": token}}

    if upload_result:
        return {"type": max_upload_type, "payload": upload_result}

    token = slot.get("token")
    if isinstance(token, str):
        return {"type": max_upload_type, "payload": {"token": token}}

    return {"type": max_upload_type, "payload": slot}


def max_api_error_detail(response: httpx.Response) -> str:
    """Текст ошибки MAX для last_error и логов."""
    try:
        data = response.json()
        code = data.get("code", "")
        message = data.get("message", data)
        return f"{code}: {message}" if code else str(message)
    except json.JSONDecodeError:
        return response.text[:500]


class MaxApiClient:
    """
    Адаптер MAX Platform API.

    Текстовые сообщения — JSON POST /messages.
    Медиа — POST /uploads, multipart на выданный URL, затем attachments в /messages.

    Ограничение MAX: в одном сообщении — только одно файловое/медиа-вложение
    (см. proto.payload: Must be only one file attachment in message).
    """

    def __init__(self, base_url: str, token: str, timeout: float = 10.0) -> None:
        self._token = token
        self._timeout = timeout
        self._json_client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers={"Authorization": token, "Content-Type": "application/json"},
        )

    async def get_chats(self) -> dict:
        response = await self._json_client.get("/chats")
        response.raise_for_status()
        return response.json()

    async def leave_chat(self, chat_id: int) -> dict:
        """
        Выход бота из беседы: DELETE /chats/{chatId}/members/me.

        После выхода беседа пропадает из GET /chats, поэтому авто-синхронизация
        каталога её больше не подтянет — вернётся только при ручном добавлении бота.
        """
        response = await self._json_client.delete(f"/chats/{chat_id}/members/me")
        response.raise_for_status()
        return response.json()

    async def request_upload_slot(self, upload_type: str) -> dict[str, Any]:
        """POST /uploads?type=image|video|audio|file → { url, token? }."""
        response = await self._json_client.post("/uploads", params={"type": upload_type})
        response.raise_for_status()
        return response.json()

    async def upload_file_multipart(
        self,
        upload_url: str,
        file_path: Path,
        *,
        upload_timeout: float | None = None,
    ) -> dict[str, Any]:
        """Загружает файл на URL из request_upload_slot (поле data)."""
        timeout = upload_timeout if upload_timeout is not None else self._timeout
        async with httpx.AsyncClient(timeout=timeout) as client:
            with file_path.open("rb") as file_handle:
                response = await client.post(
                    upload_url,
                    headers={"Authorization": self._token},
                    files={"data": (file_path.name, file_handle)},
                )
            self._raise_for_status_with_attachment_check(response)
            if not response.content:
                return {}
            return response.json()

    async def send_chat_message(
        self,
        chat_id: int,
        text: str,
        *,
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict:
        body: dict[str, Any] = {"text": text}
        if attachments:
            body["attachments"] = attachments
        response = await self._json_client.post("/messages", params={"chat_id": chat_id}, json=body)
        self._raise_for_status_with_attachment_check(response)
        return response.json()

    async def upload_local_media_and_build_attachment(
        self,
        *,
        file_path: Path,
        max_upload_type: str,
        upload_timeout: float | None = None,
    ) -> dict[str, Any]:
        """Слот загрузки → multipart → attachment для POST /messages."""
        slot = await self.request_upload_slot(max_upload_type)
        upload_url = slot.get("url")
        if not isinstance(upload_url, str) or not upload_url:
            raise httpx.HTTPError("MAX upload response missing url")

        upload_result = await self.upload_file_multipart(
            upload_url,
            file_path,
            upload_timeout=upload_timeout,
        )
        return build_max_attachment_payload(
            max_upload_type=max_upload_type,
            slot=slot,
            upload_result=upload_result,
        )

    def _raise_for_status_with_attachment_check(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        if response.status_code == 400:
            try:
                data = response.json()
                if data.get("code") == "attachment.not.ready":
                    raise httpx.HTTPStatusError(
                        "attachment.not.ready",
                        request=response.request,
                        response=response,
                    )
            except json.JSONDecodeError:
                pass
        response.raise_for_status()

    async def aclose(self) -> None:
        await self._json_client.aclose()
