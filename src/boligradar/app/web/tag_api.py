"""The endpoints for the user's own tags. The favourite is one of them."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from boligradar.app.storage.tag_store import Tag, TagColour, TagProblem, TagStore
from boligradar.model import TextKey, sentence


class TagView(BaseModel):
    id: int
    name: str
    colour: TagColour
    is_favourite: bool  # the page shows it as a star, with a name in its own language
    homes: int  # how many homes have it

    @classmethod
    def of(cls, tag: Tag) -> TagView:
        return cls(**tag._asdict())


class TagsView(BaseModel):
    tags: list[TagView]  # the favourite first, then by name
    homes: dict[int, list[int]]  # the ids of the tags of each home that has any


class TagBody(BaseModel):
    name: str
    colour: TagColour


def tag_routes(tags: TagStore) -> APIRouter:
    routes = APIRouter(prefix="/api")

    @routes.get("/tags")
    def get_tags() -> TagsView:
        """All tags, and the tags of each home. The page asks once, not once for each home."""
        return TagsView(tags=[TagView.of(tag) for tag in tags.all()], homes=tags.of_homes())

    @routes.post("/tags", status_code=201)
    def add_tag(body: TagBody) -> TagView:
        try:
            return TagView.of(tags.add(body.name, body.colour))
        except TagProblem as problem:
            raise HTTPException(422, problem.why) from problem

    @routes.put("/tags/{tag_id}", status_code=204)
    def change_tag(tag_id: int, body: TagBody) -> None:
        try:
            if not tags.change(tag_id, body.name, body.colour):
                raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_TAG))
        except TagProblem as problem:
            raise HTTPException(422, problem.why) from problem

    @routes.delete("/tags/{tag_id}", status_code=204)
    def remove_tag(tag_id: int) -> None:
        try:
            tags.remove(tag_id)
        except TagProblem as problem:
            raise HTTPException(422, problem.why) from problem

    @routes.put("/homes/{home_id}/tags/{tag_id}", status_code=204)
    def tag_home(home_id: int, tag_id: int) -> None:
        if not tags.put(home_id, tag_id):
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME_OR_TAG))

    @routes.delete("/homes/{home_id}/tags/{tag_id}", status_code=204)
    def untag_home(home_id: int, tag_id: int) -> None:
        tags.take(home_id, tag_id)

    return routes
