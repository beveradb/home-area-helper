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
