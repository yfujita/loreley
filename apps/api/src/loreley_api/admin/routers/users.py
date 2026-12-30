"""EP-16〜20: ユーザー管理。`admin` だけが呼べること(認証・ロールの検査)は guard が行う。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from loreley_api.admin.base.codes import ApiTag, ErrorCode
from loreley_api.admin.routers.request_input import (
    UsernamePath,
    read_acting_username,
    read_body_as,
    reject_any_query,
)
from loreley_api.admin.schemas.errors import error_responses
from loreley_api.admin.schemas.request_bodies import json_request_body
from loreley_api.admin.schemas.users import (
    CreateUserBody,
    SetUserPasswordBody,
    UpdateUserBody,
    User,
    UserListResponse,
)
from loreley_api.admin.services.user_management import UserManagementService

read_create_body = read_body_as(CreateUserBody)
read_update_body = read_body_as(UpdateUserBody)
read_password_body = read_body_as(SetUserPasswordBody)


def create_users_router(user_management: UserManagementService) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/users",
        tags=[ApiTag.USERS],
        responses=error_responses(ErrorCode.UNAVAILABLE),
        dependencies=[Depends(reject_any_query)],
    )
    async def list_users() -> UserListResponse:
        return await user_management.list_users()

    @router.post(
        "/users",
        status_code=201,
        tags=[ApiTag.USERS],
        responses=error_responses(ErrorCode.USERNAME_TAKEN, ErrorCode.UNAVAILABLE),
        openapi_extra=json_request_body(CreateUserBody, required=True),
        dependencies=[Depends(reject_any_query)],
    )
    async def create_user(
        body: Annotated[CreateUserBody, Depends(read_create_body)],
    ) -> User:
        return await user_management.create_user(body)

    @router.get(
        "/users/{username}",
        tags=[ApiTag.USERS],
        responses=error_responses(ErrorCode.USER_NOT_FOUND, ErrorCode.UNAVAILABLE),
    )
    async def get_user(
        username: UsernamePath,
        _query: Annotated[None, Depends(reject_any_query)],
    ) -> User:
        return await user_management.get_user(username)

    @router.put(
        "/users/{username}",
        tags=[ApiTag.USERS],
        responses=error_responses(
            ErrorCode.USER_NOT_FOUND,
            ErrorCode.VERSION_CONFLICT,
            ErrorCode.CANNOT_MODIFY_SELF,
            ErrorCode.UNAVAILABLE,
        ),
        openapi_extra=json_request_body(UpdateUserBody, required=True),
    )
    async def update_user(
        username: UsernamePath,
        _query: Annotated[None, Depends(reject_any_query)],
        body: Annotated[UpdateUserBody, Depends(read_update_body)],
        acting_username: Annotated[str, Depends(read_acting_username)],
    ) -> User:
        return await user_management.update_user(username, body, acting_username=acting_username)

    @router.put(
        "/users/{username}/password",
        tags=[ApiTag.USERS],
        responses=error_responses(
            ErrorCode.USER_NOT_FOUND,
            ErrorCode.CANNOT_MODIFY_SELF,
            ErrorCode.CANNOT_MODIFY_GUEST,
            ErrorCode.UNAVAILABLE,
        ),
        openapi_extra=json_request_body(SetUserPasswordBody, required=True),
    )
    async def set_user_password(
        username: UsernamePath,
        _query: Annotated[None, Depends(reject_any_query)],
        body: Annotated[SetUserPasswordBody, Depends(read_password_body)],
        acting_username: Annotated[str, Depends(read_acting_username)],
    ) -> User:
        return await user_management.set_password(username, body, acting_username=acting_username)

    return router
