def make_group(client, members=("Subham", "Rahul", "Priya")):
    r = client.post("/api/groups", json={"name": "Goa trip", "members": list(members)})
    assert r.status_code == 201, r.text
    return r.json()


def ids(group):
    return {m["name"]: m["id"] for m in group["members"]}


def test_probes(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").status_code == 200
    assert client.get("/api/version").json() == {"version": "1.2.3", "commit": "abc1234"}


def test_create_and_read_group(client):
    g = make_group(client, ["Subham", " subham ", "Rahul", ""])
    assert [m["name"] for m in g["members"]] == ["Subham", "Rahul"]  # trimmed, de-duplicated
    assert len(g["id"]) >= 16
    again = client.get(f"/api/groups/{g['id']}").json()
    assert again["name"] == "Goa trip"


def test_unknown_group_is_404(client):
    assert client.get("/api/groups/does-not-exist").status_code == 404


def test_expense_split_and_settle_up(client):
    g = make_group(client)
    m = ids(g)
    r = client.post(
        f"/api/groups/{g['id']}/expenses",
        json={"description": "Dinner", "amount": "900", "paid_by": m["Subham"], "split_between": list(m.values())},
    )
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["total_spent_paise"] == 90000
    assert g["balances"][str(m["Subham"])] == 60000
    assert len(g["settle_up"]) == 2

    # Rahul pays Subham back
    r = client.post(
        f"/api/groups/{g['id']}/settlements",
        json={"from_member": m["Rahul"], "to_member": m["Subham"], "amount": "300"},
    )
    g = r.json()
    assert g["balances"][str(m["Rahul"])] == 0
    assert len(g["settle_up"]) == 1


def test_expense_validation(client):
    g = make_group(client)
    m = ids(g)
    url = f"/api/groups/{g['id']}/expenses"
    bad_amount = {"description": "x", "amount": "-5", "paid_by": m["Subham"], "split_between": [m["Rahul"]]}
    assert client.post(url, json=bad_amount).status_code == 422
    outsider = {"description": "x", "amount": "5", "paid_by": 99999, "split_between": [m["Rahul"]]}
    assert client.post(url, json=outsider).status_code == 422
    too_precise = {"description": "x", "amount": "5.123", "paid_by": m["Subham"], "split_between": [m["Rahul"]]}
    assert client.post(url, json=too_precise).status_code == 422


def test_delete_expense(client):
    g = make_group(client)
    m = ids(g)
    g = client.post(
        f"/api/groups/{g['id']}/expenses",
        json={"description": "Cab", "amount": "300", "paid_by": m["Rahul"], "split_between": [m["Rahul"], m["Priya"]]},
    ).json()
    eid = g["expenses"][0]["id"]
    g = client.delete(f"/api/groups/{g['id']}/expenses/{eid}").json()
    assert g["expenses"] == [] and g["settle_up"] == []


def test_members(client):
    g = make_group(client)
    r = client.post(f"/api/groups/{g['id']}/members", json={"name": "Arjun", "upi_id": "arjun@okaxis"})
    assert r.status_code == 201
    assert client.post(f"/api/groups/{g['id']}/members", json={"name": "arjun"}).status_code == 409
    mid = r.json()["id"]
    r = client.put(f"/api/groups/{g['id']}/members/{mid}", json={"upi_id": "arjun@ybl"})
    assert r.json()["upi_id"] == "arjun@ybl"


def test_feedback_and_admin(client):
    assert client.post("/api/feedback", json={"message": "Love it", "rating": 5}).status_code == 201
    assert client.get("/api/admin/feedback").status_code == 401
    rows = client.get("/api/admin/feedback", headers={"X-Admin-Token": "test-admin"}).json()
    assert rows[0]["message"] == "Love it" and rows[0]["app_version"] == "1.2.3"


def test_metrics_use_route_templates(client):
    g = make_group(client)
    client.get(f"/api/groups/{g['id']}")
    body = client.get("/metrics").text
    assert 'route="/api/groups/{group_id}"' in body
    assert g["id"] not in body  # no per-group labels: avoids cardinality explosion
    assert "hisaab_groups_created_total" in body
    assert 'hisaab_app_info{commit="abc1234",version="1.2.3"} 1.0' in body


def test_chaos_error_returns_500_and_request_id(client):
    r = client.get("/api/chaos/error")
    assert r.status_code == 500
    r = client.get("/api/version", headers={"X-Request-ID": "trace-me"})
    assert r.headers["X-Request-ID"] == "trace-me"
