"""Pydantic schemas for the LinkedIn Writer MCP server."""

from pydantic import BaseModel, Field


class Profile(BaseModel):
    """A single writing profile loaded from a markdown file."""

    name: str
    content: str


class Profiles(BaseModel):
    """All four writing profiles used to guide post generation."""

    structure: Profile
    terminology: Profile
    character: Profile
    branding: Profile


class Post(BaseModel):
    """A LinkedIn post with its content."""

    content: str


class Review(BaseModel):
    """A review of a LinkedIn post from a specific profile perspective.

    Populated in task #013.
    """

    profile: str
    location: str
    comment: str


class PostReviews(BaseModel):
    """A collection of reviews for a LinkedIn post.

    Populated in task #013.
    """

    reviews: list[Review] = Field(default_factory=list)


class GeneratePostResult(BaseModel):
    """The result of generating a LinkedIn post, including all versions and reviews."""

    post: Post
    versions: list[Post] = Field(default_factory=list)
    reviews: list[PostReviews] = Field(default_factory=list)
