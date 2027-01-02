"""web.routes.usage_routes — 额度管理 API"""
from fastapi import APIRouter, Request, HTTPException

from core.usage import get_usage, increment_usage, unlock_usage
from web.security import usage_bucket_key

router = APIRouter(tags=["usage"])


def _check_device_id(device_id: str) -> str:
    device_id = (device_id or "").strip()
    if len(device_id) > 128:
        raise HTTPException(status_code=422, detail="device_id 长度不能超过 128")
    return device_id


@router.get("/api/usage/check")
async def check_usage(request: Request, device_id: str = ""):
    """检查设备额度（远程请求按服务端可信桶计算，不信任客户端自报 device_id）。"""
    device_id = _check_device_id(device_id)
    bucket = usage_bucket_key(request, device_id)
    if not bucket:
        return {"ok": True, "allowed": True}
    usage = get_usage(bucket)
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
    bucket = usage_bucket_key(request, device_id)
    result = increment_usage(bucket)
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

    bucket = usage_bucket_key(request, device_id)
    from core.usage import has_verified_key
    verified = has_verified_key(bucket)
    if not (verified or is_local_client(request) or is_admin_request(request)):
        raise HTTPException(status_code=403, detail="请先为本设备添加并验证通过个人 API Key 后再解锁额度")

    unlock_usage(bucket)
    return {"ok": True, "unlimited": True}
