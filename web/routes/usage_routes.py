"""web.routes.usage_routes — 额度管理 API"""
from fastapi import APIRouter, Request, HTTPException

from core.usage import get_usage, increment_usage, unlock_usage

router = APIRouter(tags=["usage"])


def _check_device_id(device_id: str) -> str:
    device_id = (device_id or "").strip()
    if len(device_id) > 128:
        raise HTTPException(status_code=422, detail="device_id 长度不能超过 128")
    return device_id


@router.get("/api/usage/check")
async def check_usage(device_id: str = ""):
    """检查设备额度。"""
    device_id = _check_device_id(device_id)
    if not device_id:
        return {"ok": True, "allowed": True}
    usage = get_usage(device_id)
    return {
        "ok": True,
        "allowed": usage["unlimited"] or usage["remaining"] > 0,
        "remaining": usage["remaining"],
        "unlimited": usage["unlimited"],
    }


@router.post("/api/usage/increment")
async def increment_usage_api(request: Request):
    """增加使用计数。"""
    from web.security import client_ip, require_rate_limit
    require_rate_limit("usage_inc", client_ip(request), 120, 60)
    data = await request.json()
    device_id = _check_device_id(data.get("device_id", ""))
    if not device_id:
        return {"ok": True}
    # 携带请求头 x-device-id 时强制一致，防止恶意替他人 device_id 刷光额度
    header_dev = (request.headers.get("x-device-id") or "").strip()
    if header_dev and header_dev != device_id:
        from web.security import is_admin_request
        if not is_admin_request(request):
            raise HTTPException(status_code=403, detail="device_id 与当前设备不一致")
    result = increment_usage(device_id)
    return {"ok": True, **result}


@router.post("/api/usage/unlock")
async def unlock_usage_api(request: Request):
    """解锁设备：必须本设备刚验证通过个人 API Key 才允许解锁。"""
    from web.security import client_ip, require_rate_limit, is_admin_request, is_local_client
    require_rate_limit("usage_unlock", client_ip(request), 30, 60, "操作过于频繁，请稍后再试")
    data = await request.json()
    device_id = _check_device_id(data.get("device_id", ""))
    if not device_id:
        raise HTTPException(status_code=422, detail="device_id 不能为空")

    header_dev = (request.headers.get("x-device-id") or "").strip()
    from core.usage import has_verified_key
    # 兼容旧客户端：允许请求头与 body 一致且本设备已验证过 Key；或本机/管理员直接解锁
    verified = has_verified_key(device_id) and (not header_dev or header_dev == device_id)
    if not (verified or is_local_client(request) or is_admin_request(request)):
        raise HTTPException(status_code=403, detail="请先为本设备添加并验证通过个人 API Key 后再解锁额度")

    unlock_usage(device_id)
    return {"ok": True, "unlimited": True}
