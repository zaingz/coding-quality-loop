"""Small shared catalog API. Run tests with python3 -m unittest."""
from dataclasses import dataclass, field


@dataclass
class Library:
    shelves: dict = field(default_factory=dict)
    newsletter: list = field(default_factory=list)

    def create(self, title, books):
        self.shelves[title] = list(books)

    def page(self, title):
        return {"title": title, "items": list(self.shelves[title])}

    def feature(self, title):
        self.newsletter.append({"shelf": title, "count": len(self.shelves[title])})

    def digest(self):
        return [self.page(entry["shelf"]) for entry in self.newsletter]
