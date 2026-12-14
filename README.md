# Flux for Hermes Agent

A web search and extract provider for [Hermes Agent](https://github.com/NousResearch/hermes-agent), backed by [Flux](https://fluxsearch.io).

Each search result carries the passages on the page that answer the query, with the people, organisations and dates in them resolved. Extract returns a page as markdown.

## Install

```bash
hermes plugins install Flux-Search/hermes-flux --enable
```

The installer asks for `FLUX_API_KEY`. Get a key at [fluxsearch.io](https://fluxsearch.io).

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
