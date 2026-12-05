import json
import respx

from conftest import fixture_text
from hah_listings import cli

SALE_URL = "https://www.redfin.com/stingray/api/gis"
RENT_URL = "https://www.redfin.com/stingray/api/v1/search/rentals"


async def no_sleep(seconds):
    no_sleep.calls.append(seconds)


def args(*argv):
    no_sleep.calls = []
    return cli._parser().parse_args(["probe", *argv])


@respx.mock
async def test_probe_makes_one_request_per_channel_and_saves(tmp_path, capsys):
    sale = respx.get(SALE_URL).respond(200, text="{}&&" + fixture_text("redfin_sale.json"))
    rent = respx.get(RENT_URL).respond(200, text=fixture_text("redfin_rent.json"))
    code = await cli.probe(args("redfin", "--save", str(tmp_path), "--min-price", "500000", "--min-beds", "2"), no_sleep)
    assert code == 0
    assert (sale.call_count, rent.call_count) == (1, 1)
    assert no_sleep.calls == [5.0]
    assert "min_price=500000" in sale.calls.last.request.url.query.decode()
    assert (tmp_path / "redfin_sale.raw").read_text().startswith("{}&&")
    assert (tmp_path / "redfin_rent.raw").exists()
    out = capsys.readouterr().out
    assert "buy: 5 homes, 5 inside the box, capped=False" in out
    assert "rent: 5 homes" in out


@respx.mock
async def test_probe_stops_at_a_block(capsys):
    sale = respx.get(SALE_URL).respond(429, text="slow down")
    rent = respx.get(RENT_URL).respond(200, text=fixture_text("redfin_rent.json"))
    assert await cli.probe(args("redfin"), no_sleep) == 3
    assert (sale.call_count, rent.call_count) == (1, 0)
    assert "BLOCKED" in capsys.readouterr().out


@respx.mock
async def test_probe_reports_errors_and_unknowns(capsys):
    respx.get(RENT_URL).respond(500, text="oops")
    assert await cli.probe(args("redfin", "--channel", "rent"), no_sleep) == 1
    assert await cli.probe(args("nosuch"), no_sleep) == 2
    assert await cli.probe(args("redfin", "--region", "gb"), no_sleep) == 2


@respx.mock
def test_main_runs_the_probe(capsys):
    respx.get(SALE_URL).respond(200, text="{}&&" + fixture_text("redfin_sale.json"))
    assert cli.main(["probe", "redfin", "--channel", "buy"]) == 0


REALTOR_URL = "https://www.realtor.com/frontdoor/graphql"
RENTCAST_SALE_URL = "https://api.rentcast.io/v1/listings/sale"
RENTCAST_RENT_URL = "https://api.rentcast.io/v1/listings/rental/long-term"


@respx.mock
async def test_probe_realtor(tmp_path, capsys):
    import json

    route = respx.post(REALTOR_URL).mock(
        side_effect=lambda request: respx.MockResponse(
            200, text=fixture_text("realtor_rent.json" if "for_rent" in request.content.decode() else "realtor_sale.json")
        )
    )
    code = await cli.probe(args("realtor", "--save", str(tmp_path), "--pause", "12", "--max-price", "5000000"), no_sleep)
    assert code == 0 and route.call_count == 2 and no_sleep.calls == [12.0]
    first = json.loads(route.calls[0].request.content)
    assert first["variables"] == {"coordinates": [-79.925, 32.775], "radius": "2.3mi", "offset": 0}
    assert "list_price: { max: 5000000 }" in first["query"]
    assert json.loads((tmp_path / "realtor_sale.raw").read_text())["data"]["homeSearch"]["count"] == 5
    out = capsys.readouterr().out
    assert "buy: 5 homes, 5 inside the box, capped=False" in out
    assert "rent: 5 homes, 5 inside the box" in out and "with photo: 4" in out


@respx.mock
async def test_probe_realtor_stops_at_a_block(capsys):
    route = respx.post(REALTOR_URL).respond(403, text="denied")
    assert await cli.probe(args("realtor"), no_sleep) == 3
    assert route.call_count == 1 and "BLOCKED" in capsys.readouterr().out


@respx.mock
async def test_probe_rentcast_needs_its_key(monkeypatch, capsys):
    sale = respx.get(RENTCAST_SALE_URL).respond(200, text=fixture_text("rentcast_sale.json"))
    rent = respx.get(RENTCAST_RENT_URL).respond(200, text=fixture_text("rentcast_rent.json"))
    assert await cli.probe(args("rentcast"), no_sleep) == 2
    assert "rentcast is not configured" in capsys.readouterr().out
    assert (sale.call_count, rent.call_count) == (0, 0)  # no key, no request
    monkeypatch.setenv("RENTCAST_KEY", "rc-probe-key")
    assert await cli.probe(args("rentcast", "--min-beds", "2"), no_sleep) == 0
    assert (sale.call_count, rent.call_count) == (1, 1)
    assert sale.calls.last.request.headers["x-api-key"] == "rc-probe-key"
    assert sale.calls.last.request.url.params["bedrooms"] == "2:*"
    out = capsys.readouterr().out
    assert "buy: 3 homes, 2 inside the box, capped=False" in out and "rc-probe-key" not in out


def test_more_and_extra_reach_the_url(monkeypatch, capsys):
    import respx as _respx
    from hah_listings import cli

    with _respx.mock:
        route = _respx.get("https://www.redfin.com/stingray/api/gis").respond(200, text="{}&&" + json.dumps({"payload": {"homes": []}}))
        assert cli.main(["probe", "redfin", "--channel", "buy", "--more", "garage=true", "--extra", "time_on_market_range=7-"]) == 0
    url = str(route.calls[0].request.url)
    assert "gar=true" in url and "time_on_market_range=7-" in url
