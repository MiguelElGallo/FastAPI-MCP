"""The same read-only inventory powers both transports."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# Keep descriptions and constraints together so OpenAPI and MCP clients see the same inputs.
Sku = Annotated[
    str,
    Field(pattern=r"^[A-Z]{2}-[0-9]{2}$", description="Catalog product code, for example NB-01."),
]
Target = Annotated[
    int,
    Field(ge=0, le=10_000, description="Desired total units on hand after restocking."),
]


class Item(BaseModel):
    """A read-only catalog entry shared by all requests."""

    model_config = ConfigDict(frozen=True)
    sku: str
    name: str
    available: int


class Preview(BaseModel):
    """A proposed order quantity that leaves the catalog unchanged."""

    sku: str
    target: int
    order: int


CATALOG: dict[str, Item] = {
    item.sku: item
    for item in (
        Item(sku="NB-01", name="Field notebook", available=14),
        Item(sku="PN-02", name="Fineliner", available=32),
        Item(sku="CL-03", name="Binder clip", available=0),
    )
}


class UnknownSku(ValueError):
    """A correctly formatted SKU is missing from this catalog."""


def get_stock(sku: Sku) -> Item:
    """Look up a product by SKU, for example NB-01."""
    if sku not in CATALOG:
        raise UnknownSku("Unknown SKU")
    return CATALOG[sku]


def plan_restock(sku: Sku, target: Target = 20) -> Preview:
    """Calculate how many units would reach the target without placing an order."""
    item = get_stock(sku)
    # Surplus stock means the order is zero, even when the target is lower than today's count.
    return Preview(sku=sku, target=target, order=max(0, target - item.available))
