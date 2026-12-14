# Flux for Hermes Agent

A web search and extract provider for [Hermes Agent](https://github.com/NousResearch/hermes-agent), backed by [Flux](https://fluxsearch.io).

Each search result carries the passages on the page that answer the query, with the people, organisations and dates in them resolved. Extract returns a page as markdown.

## Install

```bash
hermes plugins install Flux-Search/hermes-flux --enable
```

The installer asks for `FLUX_API_KEY`. Get a key at [fluxsearch.io](https://fluxsearch.io), or leave it empty and sign in through the browser.

## Sign in through the browser

Needs a Hermes with plugin OAuth sign-ins. Add this line to your profile's `.env`, `~/.hermes/.env` by default (it names the public client and is not a secret). The line and the sign-in go together: with the line but no sign-in, searches fail.

```
FLUX_OAUTH_CLIENT_ID=hermes-flux
```

Then, in your own terminal:

```bash
hermes auth add web-flux:flux
```

Choose the workspace to bill. Hermes stores the token in your profile and renews it. `hermes auth logout web-flux:flux` removes it, and you can revoke the sign-in at [app.fluxsearch.io/keys](https://app.fluxsearch.io/keys). Over SSH, paste the callback URL back into the terminal when Hermes asks.

A set `FLUX_API_KEY` is always used instead of the sign-in.

## What it sends and stores

Search queries and the URLs passed to `web_extract` go to fluxsearch.io, and each call is billed to your Flux account. The plugin writes no files. With a browser sign-in, Hermes keeps the token in the profile's auth store and the plugin never receives it.

## Use Flux for web search

Pick **Flux** under **Web Search & Extract** in `hermes tools`, or set it in `~/.hermes/config.yaml`:

```yaml
web:
  search_backend: flux
  extract_backend: flux
```

To use Flux for search only, leave `extract_backend` on another provider.

## Documentation

[fluxsearch.io/integrations/hermes](https://fluxsearch.io/integrations/hermes)

## License

MIT
