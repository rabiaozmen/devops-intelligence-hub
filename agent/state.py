import operator
from typing import Annotated, TypedDict


class AgentState(TypedDict, total=False):
    user_query: str
    tasks: list[dict]
    # Paralel executor'lar aynı anda yazacağı için "üstüne yaz" değil "ekle" kuralı şart
    results: Annotated[list[dict], operator.add]
    current_task: dict
    response: str