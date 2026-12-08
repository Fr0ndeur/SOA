from fastapi import APIRouter, HTTPException

from . import repository

router = APIRouter()


@router.get('/users')
def find_user(email: str):
    return repository.find_by_email(email)


@router.get('/users/{user_id}')
def profile(user_id: int):
    user = repository.find_by_id(user_id)
    if user is None:
        raise HTTPException(404, 'User not found')
    return user
