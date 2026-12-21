from sqlalchemy import BigInteger, Column, MetaData, String, Table, Text

metadata = MetaData()
links = Table(
    "links",
    metadata,
    Column("code", String(32), primary_key=True),
    Column("url", Text, nullable=False),
    Column("created_at", BigInteger, nullable=False),
    Column("expires_at", BigInteger),
    Column("deleted_at", BigInteger),
    Column("clicks", BigInteger, nullable=False, default=0),
    Column("token_hash", String(64), nullable=False),
)


def active_link(code: str, now: int):
    return (
        (links.c.code == code)
        & links.c.deleted_at.is_(None)
        & (links.c.expires_at.is_(None) | (links.c.expires_at > now))
    )
