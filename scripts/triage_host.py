"""Bounded synthetic host. The owner supplies authenticated GraphQL and a private receipt."""
from datetime import datetime
from pathlib import Path

from scripts.polling import Packet
from scripts.reconcile import Window
from scripts.registry import digest, require

QUERY = """query($repo:ID!,$project:ID!,$label:ID!){
viewer{id databaseId login}
repository:node(id:$repo){... on Repository{id nameWithOwner isPrivate isArchived isDisabled hasIssuesEnabled viewerPermission owner{id}
issues(states:[CLOSED,OPEN],first:3,orderBy:{field:UPDATED_AT,direction:ASC}){
pageInfo{hasNextPage} nodes{id number state title body updatedAt createdAt lastEditedAt author{... on User{id}}
milestone{id} labels(first:10){nodes{id name} pageInfo{hasNextPage}}
timelineItems(first:100){pageInfo{hasNextPage} nodes{__typename
... on LabeledEvent{id actor{... on User{id}} createdAt label{id name}}
... on UnlabeledEvent{id actor{... on User{id}} createdAt label{id name}}
... on ClosedEvent{id actor{... on User{id}} createdAt}
... on ReopenedEvent{id actor{... on User{id}} createdAt}
... on RenamedTitleEvent{id actor{... on User{id}} createdAt}
}}}}}
}
label:node(id:$label){... on Label{id name repository{id}}}
board:node(id:$project){... on ProjectV2{id owner{... on User{id}} public closed viewerCanUpdate
repositories(first:2){pageInfo{hasNextPage} nodes{id}}
fields(first:100){pageInfo{hasNextPage} nodes{__typename ... on ProjectV2SingleSelectField{id name options{id name}} ... on ProjectV2Field{id name}}}
items(first:2){pageInfo{hasNextPage} nodes{id isArchived content{... on Issue{id repository{id}}}
fieldValues(first:50){pageInfo{hasNextPage} nodes{__typename ... on ProjectV2ItemFieldSingleSelectValue{optionId field{... on ProjectV2SingleSelectField{id name}}}}}}}}}
}"""

EVENTS = {"LabeledEvent": "labeled", "UnlabeledEvent": "unlabeled",
          "ClosedEvent": "closed", "ReopenedEvent": "reopened", "RenamedTitleEvent": "renamed"}


def authorize_window(start, end, *, direct, unused, stopped):
    window = Window(start, end)
    require(direct is True and unused is True and stopped is False
            and window.open_at(start) and end - start == 3600, "consent")
    return window


def rehearsal_plist(label, host):
    require(Path(host).is_absolute() and label.startswith("factory.local."), "agent")
    return dict(Label=label, ProgramArguments=[host, "tick"], RunAtLoad=True,
                StartInterval=300, ProcessType="Background", Umask=0o077)


def stamp(raw):
    require(raw.endswith("Z"), "time")
    return int(datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp())


def nodes(block):
    require(block["pageInfo"]["hasNextPage"] is False and all(block["nodes"]), "incomplete")
    return block["nodes"]


def snapshot(issue, owner, label, name, category):
    node = issue["id"]
    require(issue["author"]["id"] == owner and issue["milestone"] is None, "scope")
    labels = nodes(issue["labels"])
    require(all(v == dict(id=label, name=name) for v in labels) and len(labels) <= 1, "label")
    events = [dict(id=node, issue=node, kind="opened", at=stamp(issue["createdAt"]), actor=owner)]
    present = False
    for event in nodes(issue["timelineItems"]):
        kind = event["__typename"]
        if kind in ("AddedToProjectV2Event", "ProjectV2ItemStatusChangedEvent",
                    "AddedToProjectEvent", "ProjectV2ItemFieldChangedEvent"):
            continue
        require(kind in EVENTS and (event["actor"] or {}).get("id"), "timeline")
        item = dict(id=event["id"], issue=node, kind=EVENTS[kind], at=stamp(event["createdAt"]),
                    actor=event["actor"]["id"])
        if item["kind"] in ("labeled", "unlabeled"):
            require(event["label"] == dict(id=label, name=name), "label")
            item["label"] = label
            require(present != (item["kind"] == "labeled"), "order")
            present = not present
        events.append(item)
    require(present == bool(labels), "drift")
    edited = issue["lastEditedAt"]
    if edited:
        events.append(dict(id=digest([node, edited]), issue=node, kind="edited", at=stamp(edited)))
    return dict(id=node, number=issue["number"], updated=stamp(issue["updatedAt"]),
                title=issue["title"], body=issue["body"], state=issue["state"].lower(),
                code_revision=edited or issue["createdAt"], labels=["type:" + category],
                gate_present=present), events


def decode(raw, link, pins):
    """Read all pages for this fixed two-issue pilot or reject overflow."""
    user, repo, board, label = (raw[name] for name in ("viewer", "repository", "board", "label"))
    require(user["id"] == link.owner == repo["owner"]["id"] == board["owner"]["id"]
            and user["databaseId"] == pins["account"] and repo["nameWithOwner"] == pins["slug"]
            and repo["id"] == link.repo and board["id"] == link.project
            and repo["isPrivate"] is True and repo["isArchived"] is False and not repo["isDisabled"]
            and repo["viewerPermission"] == "ADMIN" and repo["hasIssuesEnabled"] is True
            and board["public"] is False and board["closed"] is False and board["viewerCanUpdate"] is True
            and nodes(board["repositories"]) == [{"id": link.repo}]
            and label == dict(id=pins["label"]["node"], name=pins["name"], repository={"id": link.repo}),
            "binding")
    issues = nodes(repo["issues"])
    require(len(issues) == 2 and {i["number"] for i in issues} == {1, 2}, "fixtures")
    rows, histories = {}, {}
    for issue in issues:
        n = issue["number"]
        require(issue["id"] == pins[f"ticket{n}"]["node"], "issue")
        row, events = snapshot(issue, link.owner, label["id"], label["name"], pins["types"][str(n)])
        rows[row["id"]] = row
        histories[row["id"]] = events
    items = nodes(board["items"])
    require(len(items) == 1, "membership")
    item = items[0]
    target = pins["ticket1"]["node"]
    require(item["id"] == pins["member"]["node"] and item["isArchived"] is False
            and item["content"] == dict(id=target, repository=dict(id=link.repo)), "member")
    values = {}
    fields = nodes(board["fields"])
    for name in ("Stage", "Status"):
        expected = pins["field_" + name]
        matching = [f for f in fields if f.get("name") == name]
        require(len(matching) == 1 and matching[0]["id"] == expected["id"]
                and len(matching[0]["options"]) == len(expected["options"])
                and {o["name"]: o["id"] for o in matching[0]["options"]} == expected["options"], "field")
        choices = [f for f in nodes(item["fieldValues"]) if f.get("field", {}).get("name") == name]
        require(len(choices) <= 1, "duplicates")
        inverse = {v: k for k, v in expected["options"].items()}
        if choices:
            require(choices[0]["field"]["id"] == expected["id"] and choices[0]["optionId"] in inverse,
                    "option")
        values[name] = inverse[choices[0]["optionId"]] if choices else None
    return rows, histories, dict(issue=target, item=item["id"], linked=True, private=True,
                                 matches=1, archived=False, writable=True, **values)


class Pilot:
    """Read-only scan. The writer is a separate capability."""
    def __init__(self, journal, pins, read):
        self.journal, self.pins, self.read = journal, pins, read
        self.initial = None

    def live(self):
        self.journal.check()
        return decode(self.read(), self.journal.binding, self.pins)

    def authorize(self, scope):
        require(scope == self.journal.binding, "binding")
        current = self.live()
        if self.initial is None:
            self.initial = current
        require(self.initial[:2] == current[:2], "moving")
        return scope

    def issues(self, scope, since, cursor):
        require(scope == self.journal.binding and cursor is None, "page")
        return Packet(list(self.initial[0].values()))

    def history(self, scope, node, cursor):
        require(scope == self.journal.binding and cursor is None, "page")
        return Packet(self.initial[1][node])


class Projection:
    def __init__(self, pilot, write):
        self.pilot, self.write = pilot, write
        self.last = None

    def inspect(self, node):
        rows, history, member = self.pilot.live()
        require(member["issue"] == node and self.pilot.initial[:2] == (rows, history)
                and self.pilot.journal.inventory() == rows, "changed")
        self.last = member | {"scope": self.pilot.journal.scope}
        return self.last.copy()

    def update(self, item, field, value):
        prior = self.last
        require(prior and prior["item"] == item and field in ("Status", "Stage")
                and self.inspect(prior["issue"]) == prior, "drift")
        pins = self.pilot.pins
        opt = pins["field_" + field]
        self.write(projectId=self.pilot.journal.binding.project, itemId=item,
                   fieldId=opt["id"], optionId=opt["options"][value])


def cycle(journal, source, authority, facts, board, target, item, window, *, now, continuing):
    """Run inside the host's exclusive window lock. Only the pinned ticket has a writer."""
    from scripts.approvals import evaluate
    from scripts.reconcile import command, project_fields

    require(window.open_at(now), "window")
    try:
        require(continuing() is True, "paused")
        result = command(journal, "once", source=source, window=window, now=now)
        require(not result.get("blocked") and result["total"] >= 1, "collection")
        require(continuing() is True, "paused")
        rows = evaluate(journal, [], authority, facts, label_proof=True)
        require(target in rows and all(not row["execute"] for row in rows.values()), "scope")
        require(continuing() is True, "paused")
        task = rows[target]
        writes = project_fields(journal, task, authority, facts, board, item_id=item, now=now)
        require(continuing() is True, "paused")
        return dict(total=len(rows), added=result["added"], ready=task["ready_count"],
                    transitions=task["ready_transitions"], status=task["state"],
                    writes=writes, executions=0)
    except Exception:
        journal.freeze("incomplete", journal.stats()["retry_at"])
        raise
