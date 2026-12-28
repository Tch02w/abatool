"""Qt-free server profile persistence and verified SSH session commands."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from typing import Any, Protocol

from modules.common.json_io import json_file_lock
from modules.submitter.app_paths import APP_DATA_DIR
from modules.submitter.app_settings import SettingsChangedError, update_app_settings
from modules.submitter.queue_store import atomic_write_json
from modules.submitter.remote_connection import (
    HostKeyChanged,
    HostKeyConfirmationRequired,
    RemoteConnectionError,
    RemoteConnectionManager,
    ServerConnectionRequest,
    ServerCredentials,
    normalize_fingerprint,
)
from modules.submitter.remote_models import ServerProfileDraft

from .contracts import SCHEMA_VERSION, ApiProblem
from .events import EventStore
from .remote_job_journal import server_identity

SERVER_PROFILES_PATH = APP_DATA_DIR / "server_profiles.json"
AUTHENTICATION_MODES = frozenset({"用户名/密码", "SSH Agent", "SSH 私钥"})


class RemoteManager(Protocol):
    @property
    def connected_profile(self) -> ServerProfileDraft | None: ...

    def connect(self, request: ServerConnectionRequest) -> dict[str, Any]: ...

    def refresh(self) -> dict[str, Any]: ...

    def disconnect(self) -> str: ...

    def list_directory(self, remote_path: str = "") -> dict[str, Any]: ...

    def upload_file(
        self,
        local_path: str,
        remote_path: str,
        *,
        overwrite: bool = False,
        progress: Callable[[int, int], None] | None = None,
        cancel_requested: Callable[[], bool] | None = None,
    ) -> dict[str, Any]: ...

    def download_file(
        self,
        remote_path: str,
        local_path: str,
        *,
        overwrite: bool = False,
        progress: Callable[[int, int], None] | None = None,
        cancel_requested: Callable[[], bool] | None = None,
    ) -> dict[str, Any]: ...

    def execute_powershell(self, script: str, *, timeout: float = 30) -> str: ...

    def validate_remote_path(self, remote_path: str) -> str: ...


def _require_mapping(value: object, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ApiProblem(400, "INVALID_REMOTE_FIELD", f"{name} 必须是对象")
    return value


def _text(
    payload: Mapping[str, Any],
    name: str,
    *,
    required: bool = False,
    default: str = "",
) -> str:
    value = payload.get(name, default)
    if not isinstance(value, str):
        raise ApiProblem(
            400,
            "INVALID_REMOTE_FIELD",
            f"{name} 必须是字符串",
            details={"field": name},
        )
    cleaned = value.strip()
    if required and not cleaned:
        raise ApiProblem(
            400,
            "MISSING_REMOTE_FIELD",
            f"{name} 不能为空",
            details={"field": name},
        )
    return cleaned


def _profile_from_payload(payload: object) -> ServerProfileDraft:
    value = _require_mapping(payload, "profile")
    allowed_fields = {
        "profileName",
        "host",
        "username",
        "authentication",
        "hostFingerprint",
        "abaqusCommand",
        "computeRoot",
        "allowedRoots",
        "port",
        "privateKeyPath",
    }
    unknown = sorted(set(value) - allowed_fields)
    if unknown:
        raise ApiProblem(
            400,
            "UNKNOWN_FIELDS",
            "服务器配置包含未知字段",
            details={"fields": unknown},
        )
    port = value.get("port", 22)
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ApiProblem(
            400,
            "INVALID_REMOTE_PORT",
            "服务器端口必须在 1–65535 之间",
        )
    authentication = _text(
        value,
        "authentication",
        default="用户名/密码",
    )
    if authentication not in AUTHENTICATION_MODES:
        raise ApiProblem(
            400,
            "INVALID_AUTHENTICATION_MODE",
            "不支持的服务器认证方式",
        )
    roots = value.get("allowedRoots", [])
    if not isinstance(roots, list) or any(not isinstance(root, str) for root in roots):
        raise ApiProblem(
            400,
            "INVALID_REMOTE_FIELD",
            "allowedRoots 必须是字符串数组",
        )
    allowed_roots = tuple(dict.fromkeys(root.strip() for root in roots if root.strip()))
    return ServerProfileDraft(
        profile_name=_text(value, "profileName", required=True),
        host=_text(value, "host", required=True),
        username=_text(value, "username", required=True),
        authentication=authentication,
        host_fingerprint=normalize_fingerprint(_text(value, "hostFingerprint")),
        abaqus_command=_text(value, "abaqusCommand", default="abaqus.bat")
        or "abaqus.bat",
        compute_root=_text(value, "computeRoot"),
        allowed_roots=allowed_roots,
        port=port,
        private_key_path=_text(value, "privateKeyPath"),
    )


def file_request_identity(payload: Mapping[str, Any]) -> dict | None:
    if "expectedProfile" not in payload:
        return None
    if "sourceOperationId" in payload:
        raise ApiProblem(400, "CONFLICTING_REMOTE_TARGET", "历史作业文件使用该作业记录的服务器身份。")
    return server_identity(_profile_from_payload(payload["expectedProfile"]))


def _profile_payload(profile: ServerProfileDraft) -> dict[str, Any]:
    return {
        "profileName": profile.profile_name,
        "host": profile.host,
        "username": profile.username,
        "authentication": profile.authentication,
        "hostFingerprint": profile.host_fingerprint,
        "abaqusCommand": profile.abaqus_command,
        "computeRoot": profile.compute_root,
        "allowedRoots": list(profile.allowed_roots),
        "port": profile.port,
        "privateKeyPath": profile.private_key_path,
    }


def _read_legacy_server(path: Path) -> tuple[dict, ServerProfileDraft | None]:
    """Read the single server that PySide saved alongside its other settings."""
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}, None
    if not isinstance(settings, dict):
        raise TypeError("旧版配置文件格式无效")
    values = settings.get("remote_server", {})
    if not isinstance(values, dict):
        raise TypeError("旧版服务器配置格式无效")
    if not any(values.get(field) for field in ("profile_name", "host", "username")):
        return {}, None
    profile = _profile_from_payload({
        "profileName": values.get("profile_name") or values.get("host"),
        "host": values.get("host"), "username": values.get("username"),
        "authentication": values.get("authentication", "SSH 私钥"),
        "hostFingerprint": values.get("host_fingerprint", ""),
        "abaqusCommand": values.get("abaqus_command", "abaqus.bat"),
        "computeRoot": values.get("compute_root", ""),
        "allowedRoots": values.get("allowed_roots", []),
        "port": values.get("port", 22), "privateKeyPath": values.get("private_key_path", ""),
    })
    return values, profile


class RemoteServerService:
    """Own persisted non-secret profiles and one live verified SSH session."""

    def __init__(
        self,
        event_store: EventStore,
        profiles_path: str | Path | None = None,
        manager: RemoteManager | None = None,
    ) -> None:
        self._event_store = event_store
        self._profiles_path = Path(profiles_path or SERVER_PROFILES_PATH)
        self._legacy_path = self._profiles_path.with_name("config.json")
        self._manager = manager or RemoteConnectionManager()
        self._lock = threading.RLock()
        self._snapshot_lock = threading.Lock()
        self._activity = ""
        self._native_bytes: bytes | None = None
        self._hidden_legacy_name = ""
        self._native_profiles, self._load_error = self._load_profiles()
        self._legacy_error = ""
        self._legacy_values: dict = {}
        self._legacy_profile: ServerProfileDraft | None = None
        if self._profiles_path.resolve() != self._legacy_path.resolve():
            try:
                self._legacy_values, self._legacy_profile = _read_legacy_server(self._legacy_path)
            except (OSError, TypeError, ValueError, ApiProblem) as exc:
                self._legacy_error = f"无法读取旧版服务器配置：{exc}"
        self._profiles = self._combined_profiles()
        self._connection_status = "disconnected"
        self._connected_profile_name = ""
        self._pending_fingerprint = ""
        self._rotation: tuple[ServerProfileDraft, str] | None = None
        self._resource: dict[str, Any] | None = None
        self._last_error = ""
        self._publish_snapshot_locked()

    def snapshot(self) -> dict[str, Any]:
        # Remote commands keep their identity/session lock. Readers only copy a
        # complete published value and never wait for SSH, SFTP or PowerShell.
        with self._snapshot_lock:
            result = deepcopy(self._published_snapshot)
        return result

    def _publish_snapshot_locked(self) -> None:
        result = deepcopy(self._snapshot_locked())
        result["connection"].update(busy=bool(self._activity), activity=self._activity)
        profile = self._manager.connected_profile if self._connection_status == "connected" else None
        with self._snapshot_lock:
            self._published_snapshot = result
            self._published_file_identity = server_identity(profile) if profile is not None else None

    def file_transfer_identity(self, expected: dict | None) -> dict:
        # A queued transfer may already own the communication lock. Admission
        # uses the last published session, then the worker verifies it under that lock.
        with self._snapshot_lock:
            active = self._published_file_identity
            if active is None or (expected is not None and expected != active):
                raise ApiProblem(409, "REMOTE_CONNECTION_CHANGED", "请重新连接所选服务器，再次选择传输文件。")
            return deepcopy(active)

    @contextmanager
    def _communication(self, activity):
        with self._lock:
            previous = self._activity
            self._activity = activity
            self._publish_snapshot_locked()
            try:
                yield
            finally:
                self._activity = previous
                self._publish_snapshot_locked()

    def execute(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        schema_version = payload.get("schemaVersion")
        if schema_version != SCHEMA_VERSION:
            raise ApiProblem(
                400,
                "UNSUPPORTED_SCHEMA_VERSION",
                "不支持的服务器命令架构版本",
            )
        action = _text(payload, "action", required=True)
        allowed = {
            "schemaVersion",
            "action",
            "profile",
            "profileName",
            "credentials",
            "confirmFingerprint",
            "saveProfile",
        }
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ApiProblem(
                400,
                "UNKNOWN_FIELDS",
                "服务器命令包含未知字段",
                details={"fields": unknown},
            )
        activity = {
            "connect": "正在连接服务器", "disconnect": "正在断开服务器",
            "refresh": "正在刷新远端资源", "saveProfile": "正在保存服务器配置",
            "deleteProfile": "正在删除服务器配置",
        }.get(action, "正在处理服务器配置")
        with self._communication(activity):
            if action in {"refresh", "disconnect"} and payload.get("profile") is not None:
                expected = server_identity(_profile_from_payload(payload["profile"]))
                try:
                    self._verify_profile_locked(expected)
                except RemoteConnectionError as exc:
                    raise ApiProblem(409, "REMOTE_CONNECTION_CHANGED", str(exc)) from exc
            if action == "saveProfile":
                profile = _profile_from_payload(payload.get("profile"))
                self._check_saved_pin(profile)
                self._save_profile(profile)
            elif action == "deleteProfile":
                self._delete_profile(_text(payload, "profileName", required=True))
            elif action == "connect":
                self._connect(payload)
            elif action == "cancelHostKeyReview":
                profile = _profile_from_payload(payload.get("profile"))
                observed = normalize_fingerprint(_text(payload, "confirmFingerprint", required=True))
                if self._rotation == (profile, observed):
                    self._rotation = None
                    self._pending_fingerprint = ""
                    self._connected_profile_name = ""
                    self._connection_status = "disconnected"
                    self._last_error = ""
            elif action == "refresh":
                self._refresh()
            elif action == "disconnect":
                self._disconnect()
            else:
                raise ApiProblem(
                    400,
                    "UNSUPPORTED_REMOTE_ACTION",
                    f"不支持的服务器操作：{action}",
                )
            return deepcopy(self._snapshot_locked())

    def browse(self, payload: Mapping[str, Any], *, expected_profile: dict | None = None) -> dict[str, Any]:
        if payload.get("schemaVersion") != SCHEMA_VERSION:
            raise ApiProblem(
                400,
                "UNSUPPORTED_SCHEMA_VERSION",
                "不支持的远端目录请求架构版本",
            )
        unknown = sorted(set(payload) - {"schemaVersion", "path"})
        if unknown:
            raise ApiProblem(
                400,
                "UNKNOWN_FIELDS",
                "远端目录请求包含未知字段",
                details={"fields": unknown},
            )
        with self._communication("正在读取远端目录"):
            try:
                self._verify_profile_locked(expected_profile)
            except RemoteConnectionError as exc:
                raise ApiProblem(409, "REMOTE_CONNECTION_CHANGED", str(exc)) from exc
            try:
                result = self._manager.list_directory(_text(payload, "path"))
            except RemoteConnectionError as exc:
                raise ApiProblem(502, "REMOTE_BROWSE_FAILED", str(exc)) from exc
        return {"schemaVersion": SCHEMA_VERSION, **result}

    def transfer_file(
        self,
        *,
        direction: str,
        source: str,
        destination: str,
        overwrite: bool,
        progress: Callable[[int, int], None],
        cancel_requested: Callable[[], bool],
        expected_profile: dict | None = None,
    ) -> dict[str, Any]:
        with self._communication("正在传输文件"):
            self._verify_profile_locked(expected_profile)
            if direction == "upload":
                return self._manager.upload_file(
                    source,
                    destination,
                    overwrite=overwrite,
                    progress=progress,
                    cancel_requested=cancel_requested,
                )
            if direction == "download":
                return self._manager.download_file(
                    source,
                    destination,
                    overwrite=overwrite,
                    progress=progress,
                    cancel_requested=cancel_requested,
                )
        raise ApiProblem(400, "INVALID_TRANSFER_DIRECTION", "文件传输方向无效")

    def connected_profile(self, expected_profile: dict | None = None) -> ServerProfileDraft:
        with self._lock:
            if self._connection_status != "connected":
                raise RemoteConnectionError("连接不可用，请在计算资源中重新连接原服务器。")
            self._verify_profile_locked(expected_profile)
            profile = self._manager.connected_profile
            if profile is None:
                raise RemoteConnectionError("尚未连接服务器。")
            return profile

    def execute_powershell(self, script: str, *, timeout: float = 30, expected_profile: dict | None = None) -> str:
        with self._communication("正在与服务器通信"):
            self._verify_profile_locked(expected_profile)
            try:
                return self._manager.execute_powershell(script, timeout=timeout)
            except RemoteConnectionError as exc:
                self._connection_status = "error"
                self._resource = None
                self._last_error = str(exc)
                raise

    def validate_remote_path(self, remote_path: str, expected_profile: dict | None = None) -> str:
        with self._lock:
            self._verify_profile_locked(expected_profile)
            return self._manager.validate_remote_path(remote_path)

    def _verify_profile_locked(self, expected):
        if expected is not None and (self._connection_status != "connected" or self._manager.connected_profile is None
                or server_identity(self._manager.connected_profile) != expected):
            if not expected.get("host") or not expected.get("port"):
                raise RemoteConnectionError("记录缺少原服务器的地址或端口，无法核对连接。")
            raise RemoteConnectionError(
                f"请在计算资源中连接原服务器 {expected['host']}:{expected['port']}，"
                "核对登录用户、主机指纹和计算目录后重试。"
            )

    def requested_identity(self, payload):
        with self._lock:
            profile = (_profile_from_payload(payload["profile"]) if payload.get("profile") is not None
                       else self._profiles.get(_text(payload, "profileName", required=True)))
            if profile is None:
                raise ApiProblem(404, "REMOTE_PROFILE_NOT_FOUND", "服务器配置不存在")
            identity = server_identity(profile)
            confirmed = normalize_fingerprint(_text(payload, "confirmFingerprint"))
            if confirmed:
                identity["fingerprint"] = confirmed
            return identity

    def close(self) -> None:
        with self._communication("正在断开服务器"):
            try:
                self._manager.disconnect()
            finally:
                self._connection_status = "disconnected"
                self._connected_profile_name = ""
                self._resource = None

    def _check_saved_pin(self, profile: ServerProfileDraft) -> ServerProfileDraft | None:
        self._check_native_revision()
        if self._is_legacy_entry(profile.profile_name):
            try:
                _, current = _read_legacy_server(self._legacy_path)
            except (OSError, TypeError, ValueError, ApiProblem) as exc:
                raise ApiProblem(409, "REMOTE_PROFILE_CHANGED", "旧版服务器配置无法读取，请检查文件后重开应用。") from exc
            if current != self._legacy_profile:
                raise ApiProblem(409, "REMOTE_PROFILE_CHANGED", "设置已被其他窗口更改，请重开应用后再操作。")
        saved = self._profiles.get(profile.profile_name)
        if saved and saved.host_fingerprint and saved.host_fingerprint != profile.host_fingerprint:
            raise ApiProblem(409, "REMOTE_PROFILE_KEY_CONFLICT", "配置中的主机指纹已变更，请重新载入该配置并核对。")
        return saved

    def _connect(self, payload: Mapping[str, Any]) -> None:
        profile_payload = payload.get("profile")
        if profile_payload is None:
            profile_name = _text(payload, "profileName", required=True)
            profile = self._profiles.get(profile_name)
            if profile is None:
                raise ApiProblem(404, "REMOTE_PROFILE_NOT_FOUND", "服务器配置不存在")
        else:
            profile = _profile_from_payload(profile_payload)

        credentials_payload = _require_mapping(payload.get("credentials", {}), "credentials")
        credential_unknown = sorted(
            set(credentials_payload) - {"password", "privateKeyPassphrase"}
        )
        if credential_unknown:
            raise ApiProblem(
                400,
                "UNKNOWN_FIELDS",
                "认证信息包含未知字段",
                details={"fields": credential_unknown},
            )
        credentials = ServerCredentials(
            password=_text(credentials_payload, "password"),
            private_key_passphrase=_text(
                credentials_payload,
                "privateKeyPassphrase",
            ),
        )
        save_profile = payload.get("saveProfile", True)
        if not isinstance(save_profile, bool):
            raise ApiProblem(400, "INVALID_REMOTE_FIELD", "saveProfile 必须是布尔值")
        if save_profile and self._load_error:
            raise ApiProblem(
                409,
                "REMOTE_PROFILES_CORRUPT",
                "服务器配置文件损坏，已拒绝覆盖原文件",
                details={"message": self._load_error},
            )
        confirmed = normalize_fingerprint(_text(payload, "confirmFingerprint"))
        saved = self._check_saved_pin(profile)
        rotation = self._rotation
        self._rotation = None
        self._pending_fingerprint = ""
        replacing_pin = bool(profile.host_fingerprint and confirmed and confirmed != profile.host_fingerprint)
        if replacing_pin and (saved != profile or rotation != (profile, confirmed)):
            raise ApiProblem(409, "REMOTE_HOST_KEY_REVIEW_EXPIRED", "主机指纹核对已失效，请从已保存的配置重新连接。")
        if confirmed:
            profile = ServerProfileDraft(
                **{
                    **profile.__dict__,
                    "host_fingerprint": confirmed,
                }
            )
        if self._connection_status == "connected":
            self._manager.disconnect()
        self._connection_status = "connecting"
        self._connected_profile_name = ""
        self._pending_fingerprint = ""
        self._last_error = ""
        self._resource = None
        self._publish_snapshot_locked()
        try:
            resource = self._manager.connect(
                ServerConnectionRequest(profile=profile, credentials=credentials)
            )
        except HostKeyChanged as exc:
            self._connection_status = "error"
            self._last_error = str(exc)
            if not confirmed and saved == profile:
                self._rotation = (profile, exc.fingerprint)
                self._connected_profile_name = profile.profile_name
                self._pending_fingerprint = exc.fingerprint
                raise ApiProblem(409, "REMOTE_HOST_KEY_CHANGED", str(exc)) from exc
            raise ApiProblem(502, "REMOTE_CONNECTION_FAILED", str(exc)) from exc
        except HostKeyConfirmationRequired as exc:
            self._connection_status = "confirmationRequired"
            self._pending_fingerprint = exc.fingerprint
            self._resource = None
            return
        except RemoteConnectionError as exc:
            self._connection_status = "error"
            self._last_error = str(exc)
            self._resource = None
            raise ApiProblem(502, "REMOTE_CONNECTION_FAILED", str(exc)) from exc

        verified_profile = ServerProfileDraft(
            **{
                **profile.__dict__,
                "host_fingerprint": str(resource.get("host_fingerprint") or confirmed),
            }
        )
        if save_profile:
            try:
                self._save_profile(verified_profile)
            except (OSError, ApiProblem) as exc:
                self._manager.disconnect()
                self._connection_status = "error"
                self._last_error = f"无法保存已验证的服务器配置：{exc}"
                if isinstance(exc, ApiProblem):
                    raise
                raise ApiProblem(500, "REMOTE_PROFILE_SAVE_FAILED", self._last_error) from exc
        self._connection_status = "connected"
        self._connected_profile_name = verified_profile.profile_name
        self._pending_fingerprint = ""
        self._resource = resource
        self._event_store.append(
            aggregate_type="remoteServer",
            aggregate_id=verified_profile.profile_name,
            kind="remote.server.connected",
            version=1,
            payload={"host": verified_profile.host},
        )

    def _refresh(self) -> None:
        try:
            self._resource = self._manager.refresh()
        except RemoteConnectionError as exc:
            self._connection_status = "error"
            self._resource = None
            self._last_error = str(exc)
            raise ApiProblem(502, "REMOTE_REFRESH_FAILED", str(exc)) from exc
        self._connection_status = "connected"
        self._last_error = ""

    def _disconnect(self) -> None:
        self._rotation = None
        profile_name = self._manager.disconnect()
        self._connection_status = "disconnected"
        self._connected_profile_name = ""
        self._pending_fingerprint = ""
        self._resource = None
        self._last_error = ""
        if profile_name:
            self._event_store.append(
                aggregate_type="remoteServer",
                aggregate_id=profile_name,
                kind="remote.server.disconnected",
                version=1,
                payload={},
            )

    def _save_profile(self, profile: ServerProfileDraft) -> None:
        if self._load_error:
            raise ApiProblem(
                409,
                "REMOTE_PROFILES_CORRUPT",
                "服务器配置文件损坏，已拒绝覆盖原文件",
                details={"message": self._load_error},
            )
        self._store_change(profile.profile_name, profile)
        self._rotation = None
        self._pending_fingerprint = ""

    def _delete_profile(self, profile_name: str) -> None:
        if self._load_error:
            raise ApiProblem(
                409,
                "REMOTE_PROFILES_CORRUPT",
                "服务器配置文件损坏，已拒绝覆盖原文件",
                details={"message": self._load_error},
            )
        if self._connection_status == "connected" and profile_name == self._connected_profile_name:
            raise ApiProblem(409, "REMOTE_PROFILE_CONNECTED", "请先断开该服务器")
        if profile_name not in self._profiles:
            raise ApiProblem(404, "REMOTE_PROFILE_NOT_FOUND", "服务器配置不存在")
        self._store_change(profile_name, None)
        self._rotation = None
        self._pending_fingerprint = ""

    def _load_profiles(self) -> tuple[dict[str, ServerProfileDraft], str]:
        try:
            self._native_bytes = self._profiles_path.read_bytes()
            payload = json.loads(self._native_bytes)
        except FileNotFoundError:
            return {}, ""
        except (OSError, ValueError) as exc:
            return {}, str(exc)
        if not isinstance(payload, dict) or not isinstance(payload.get("profiles"), list):
            return {}, "服务器配置文件格式无效"
        hidden = payload.get("hiddenLegacyProfileName", "")
        if not isinstance(hidden, str):
            return {}, "旧版服务器隐藏标记无效"
        self._hidden_legacy_name = hidden
        profiles: dict[str, ServerProfileDraft] = {}
        try:
            for item in payload.get("profiles", []):
                profile = _profile_from_payload(item)
                profiles[profile.profile_name] = profile
        except ApiProblem as exc:
            return {}, exc.message
        return profiles, ""

    def _combined_profiles(self) -> dict[str, ServerProfileDraft]:
        profiles = self._native_profiles.copy()
        old = self._legacy_profile
        if old is not None and old.profile_name != self._hidden_legacy_name:
            profiles.setdefault(old.profile_name, old)
        return profiles

    def _is_legacy_entry(self, name: str) -> bool:
        return (self._legacy_profile is not None and self._legacy_profile.profile_name == name
                and name not in self._native_profiles and name != self._hidden_legacy_name)

    def _check_native_revision(self) -> None:
        try:
            current = self._profiles_path.read_bytes()
        except FileNotFoundError:
            current = None
        if current != self._native_bytes:
            raise ApiProblem(409, "REMOTE_PROFILE_CHANGED", "服务器配置已变化，请重开应用后再操作。")

    def _store_change(self, name: str, replacement: ServerProfileDraft | None) -> None:
        # A legacy-only entry has one authoritative location shared with the Qt editor.
        # Serialize across custom-profile backends too, and reject stale client snapshots.
        with json_file_lock(self._profiles_path):
            self._check_native_revision()
            old = self._legacy_profile
            legacy_match = old is not None and old.profile_name == name
            if self._is_legacy_entry(name):
                values = replacement.persistent_payload() if replacement is not None else {}
                try:
                    update_app_settings({"remote_server": values}, path=self._legacy_path,
                                        expected={"remote_server": self._legacy_values})
                except SettingsChangedError as exc:
                    raise ApiProblem(409, "REMOTE_PROFILE_CHANGED", str(exc)) from exc
                except OSError as exc:
                    raise ApiProblem(500, "REMOTE_PROFILE_SAVE_FAILED", f"无法更新旧版服务器配置：{exc}") from exc
                self._legacy_profile, self._legacy_values = replacement, values
            else:
                profiles = self._native_profiles.copy()
                hidden = self._hidden_legacy_name
                if replacement is None:
                    profiles.pop(name)
                    if legacy_match:
                        hidden = name
                else:
                    profiles[name] = replacement
                payload = {"profiles": [_profile_payload(item) for item in profiles.values()]}
                if hidden:
                    payload["hiddenLegacyProfileName"] = hidden
                atomic_write_json(self._profiles_path, payload)
                self._native_bytes = self._profiles_path.read_bytes()
                self._native_profiles, self._hidden_legacy_name = profiles, hidden
            self._profiles = self._combined_profiles()

    def _snapshot_locked(self) -> dict[str, Any]:
        active = self._manager.connected_profile if self._connection_status == "connected" else None
        target = _profile_payload(active) if active is not None else None
        if target is not None:
            # Submission recovery needs the verified endpoint, not a login configuration.
            target.pop("privateKeyPath")
            target.pop("authentication")
        return {
            "schemaVersion": SCHEMA_VERSION,
            "profiles": [
                _profile_payload(profile)
                for profile in sorted(
                    self._profiles.values(),
                    key=lambda item: item.profile_name.casefold(),
                )
            ],
            "profilesError": self._load_error or self._legacy_error,
            "connection": {
                "status": self._connection_status,
                "busy": False,
                "activity": "",
                "profileName": self._connected_profile_name,
                "profile": target,
                "pendingFingerprint": self._pending_fingerprint,
                "lastError": self._last_error,
                "resource": self._resource,
            },
            "eventCursor": self._event_store.cursor,
        }


__all__ = ["SERVER_PROFILES_PATH", "RemoteManager", "RemoteServerService"]
