"""Semantic and control-flow analysis built on `parser/` and `semantic/`.

This layer sits above `parser/` (pure syntax) and `semantic/` (scopes, symbols, models) and beneath
`classifiers/`, `resolvers/`, `handlers/` and `rules/`. Callers import directly from each thematic module;
this package defines no monolithic re-export facade.
"""
