import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from app.plugins import mini4k
from app.schemas.types import MediaSource, MediaType


@pytest.fixture
def plugin(monkeypatch):
    helper = Mock()
    monkeypatch.setattr(mini4k, "SitesHelper", lambda: helper)
    monkeypatch.setattr("app.sdk.plugin.base.PluginChain", Mock())
    instance = mini4k.Mini4k()
    monkeypatch.setattr(instance, "get_data", {"cookies": "sid=test"}.get)
    instance.init_plugin({"enabled": True})
    assert helper.add_indexer.call_args.kwargs["domain"] == instance.INDEXER_DOMAIN
    return instance


@pytest.mark.parametrize("imdb", ["tt1234567", ""])
def test_movie_search(plugin, monkeypatch, imdb):
    client = plugin._client()
    monkeypatch.setattr(plugin, "_client", lambda: client)
    client.search_movies = Mock(return_value=[{"page_url": "/movie/1"}])
    client.get_with_auth = Mock(return_value=SimpleNamespace(status_code=200, text=f"""
        <a class="imdb-link" href="/title/{imdb}/"></a>
        <div class="reference-torrent"><div class="views-element-container">
        <table><tbody><tr><td class="views-field-title"><a>Movie</a></td>
        <td><a download href="/1.torrent"></a></td><td>1 GB</td><td>今天</td>
        </tr></tbody></table></div></div>"""))
    site = {"domain": plugin.INDEXER_DOMAIN, "id": 42, "name": "Mini4k"}
    refresh = plugin.get_module()["async_refresh_torrents"]
    assert asyncio.run(refresh(site, "Movie", mtype=MediaType.TV)) == []
    client.search_movies.assert_not_called()
    torrent, = asyncio.run(refresh(site, "Movie", page=2, mtype=MediaType.MOVIE))
    client.search_movies.assert_called_once_with("Movie", page=2)
    assert torrent.media_source == (MediaSource.IMDb if imdb else None)
    assert torrent.media_id == (imdb or None)
    assert torrent.enclosure == "https://mini4k.io/1.torrent"
    assert torrent.site == 42 and torrent.site_cookie == "sid=test"
    assert torrent.size > 0


def test_reject_external_movie(plugin):
    with pytest.raises(ValueError, match="Mini4k"):
        plugin.api_movie("https://example.org/movie")


def test_agent_and_config(plugin, monkeypatch):
    assert {tool(session_id="test", user_id="test").name for tool in plugin.get_agent_tools()} == {
        "mini4k_search_torrents", "mini4k_login",
    }
    _, defaults = plugin.get_form()
    assert not defaults["enabled"]
    monkeypatch.setattr(plugin, "login", Mock(return_value=(True, "ok")))
    save = Mock()
    monkeypatch.setattr(plugin, "update_config", save)
    plugin.init_plugin({**defaults, "onlyonce": True})
    plugin.login.assert_called_once()
    save.assert_called_once_with({**defaults, "onlyonce": False})
    assert plugin.get_module() == {}
