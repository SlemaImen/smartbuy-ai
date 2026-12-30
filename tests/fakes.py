"""Fake offers shared by the tests."""

from smolagents import ChatMessage, MessageRole, Model
from smolagents.models import ChatMessageToolCall, ChatMessageToolCallFunction

from qavyn.infrastructure.external.serpapi.google_shopping import GoogleShoppingSearch, google_shopping_result_to_product

OFFERS = [
    {"product_id": "a", "title": "Samsung Galaxy A55 8 Go RAM 128 Go", "extracted_price": 300.0,
     "rating": 4.5, "reviews": 900, "source": "Shop A", "link": "https://example.com/a",
     "thumbnail": "https://example.com/a.jpg", "immersive_product_page_token": "tok-a"},
    {"product_id": "b", "title": "Google Pixel 9 12 Go RAM 256 Go", "extracted_price": 650.0,
     "rating": 4.7, "reviews": 500, "source": "Shop B"},
    {"product_id": "c", "title": "Xiaomi Redmi Note 14 256 Go", "extracted_price": 180.0,
     "source": "Shop C", "second_hand_condition": "reconditionné"},
    {"product_id": "d", "title": "Samsung Galaxy S25 Ultra 512 Go", "extracted_price": 1300.0,
     "rating": 4.8, "reviews": 80, "source": "Shop D"},
]


def fake_search(calls: list | None = None):
    def search(query, country="BE", **kwargs):
        if calls is not None:
            calls.append((query, country))
        products = [google_shopping_result_to_product(o, country) for o in OFFERS]
        return GoogleShoppingSearch(products=products, status="live")

    return search


class FakeModel(Model):
    """A language model that gives scripted final answers. An exception in the script is raised."""

    def __init__(self, answers: list):
        super().__init__(model_id="fake")
        self.answers = list(answers)
        self.calls = 0

    def generate(self, messages, **kwargs) -> ChatMessage:
        self.calls += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return ChatMessage(role=MessageRole.ASSISTANT, content="", tool_calls=[ChatMessageToolCall(
            id=f"c{self.calls}", type="function",
            function=ChatMessageToolCallFunction(name="final_answer", arguments=answer),
        )])
