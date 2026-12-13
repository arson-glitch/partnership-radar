from datetime import UTC, datetime
from types import SimpleNamespace

from radar import notion
from radar.db import connect

NOW = datetime(2026, 12, 13, tzinfo=UTC)


class FakeNotion:
    """Keeps tables and rows in memory, in the shape Notion's API returns them."""

    def __init__(self):
        self.tables, self.rows, self.top = {}, {}, []
        self.blocks = SimpleNamespace(
            children=SimpleNamespace(list=self.children, append=self.append)
        )
        self.databases = SimpleNamespace(retrieve=self.database, create=self.create_table)
        self.data_sources = SimpleNamespace(query=self.query)
        self.pages = SimpleNamespace(create=self.create_page, update=self.update_page)

    def children(self, _):
        return {"results": list(self.top), "has_more": False}

    def append(self, _, children):
        self.top += children

    def database(self, id):
        return {"data_sources": [{"id": id}]}

    def create_table(self, parent, title, initial_data_source):
        name = title[0]["text"]["content"]
        self.rows[name] = []
        self.top.append({"type": "child_database", "id": name, "child_database": {"title": name}})
        return self.database(name)

    def query(self, source):
        return {"results": list(self.rows[source]), "has_more": False}

    def _stored(self, properties):
        out = {}
        for name, value in properties.items():
            (kind, content), *_ = value.items()
            if kind in ("title", "rich_text"):
                content = [{"plain_text": t["text"]["content"]} for t in content]
            out[name] = {"type": kind, kind: content}
        return out

    def create_page(self, parent, properties, children=()):
        rows = self.rows[parent["data_source_id"]]
        page = {
            "id": len(rows),
            "url": "u",
            "properties": self._stored(properties),
            "children": children,
        }
        rows.append(page)
        return page

    def update_page(self, id, properties):
        self.rows["Partnerships"][id]["properties"] |= self._stored(properties)


def add(db, n, brand="Acme", talent="Jane Doe"):
    db.execute(
        "INSERT INTO articles (id, source_id, source_name, url, title, text, published_at)"
        " VALUES (?, 'demo', ?, ?, 'T', 'x', '2026-12-10T00:00:00+00:00')",
        (f"a{n}", f"Paper {n}", f"https://example.com/{n}"),
    )
    db.execute(
        "INSERT INTO mentions (article_id, brand, talent, type, category, stage, evidence)"
        " VALUES (?, ?, ?, 'campaign', 'beauty', 'new', 'quote')",
        (f"a{n}", brand, talent),
    )


def test_publishing_twice_adds_nothing_and_keeps_human_edits():
    db, fake = connect(":memory:"), FakeNotion()
    add(db, 1)
    notion.publish(db, fake, "page", NOW, 7)
    row = fake.rows["Partnerships"][0]["properties"]
    row["Review"]["select"] = {"name": "Confirmed"}
    row["Category"]["select"] = {"name": "Fashion"}
    add(db, 2)
    result = notion.publish(db, fake, "page", NOW, 7)
    assert result["partnerships"] == {"added": 0, "updated": 1, "unchanged": 0}
    assert "left unchanged" in result["digest"]
    assert len(fake.rows["Weekly digests"]) == 1
    assert row["Review"]["select"]["name"] == "Confirmed"
    assert row["Category"]["select"]["name"] == "Fashion"


def test_digest_is_a_draft_without_partnerships_marked_wrong():
    db, fake = connect(":memory:"), FakeNotion()
    add(db, 1)
    add(db, 2, "Rival", "John Roe")
    notion.publish(db, fake, "page", NOW, 7)
    fake.rows["Partnerships"][1]["properties"]["Review"]["select"] = {"name": "Wrong"}
    fake.rows["Weekly digests"].clear()
    notion.publish(db, fake, "page", NOW, 7)
    (page,) = fake.rows["Weekly digests"]
    assert page["properties"]["Status"]["select"]["name"] == "Draft"
    assert "Acme" in str(page["children"])
    assert "Rival" not in str(page["children"])


def test_digest_text_keeps_bold_and_links():
    (block,) = notion.blocks("- **A × B** (campaign), today. [Paper](<https://example.com/x(1)>)")
    bold, middle, link = block["bulleted_list_item"]["rich_text"]
    assert bold["text"]["content"] == "A × B" and bold["annotations"]["bold"]
    assert middle["text"]["content"] == " (campaign), today. "
    assert link["text"]["link"]["url"] == "https://example.com/x(1)"
