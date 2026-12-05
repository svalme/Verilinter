"""Views of the language constructs a rule reads several facts from.

A view takes one syntax node and answers the questions about that construct in one place (`case.has_default`,
`case.items`), where the functions of the query modules answer them one node argument at a time. A view holds only the node,
reads each fact when asked, and gets it from the query function, so the logic and its caching stay where they are. It
sits above `parser` (it imports the public syntax facade) and beneath the rules, handlers and classifiers that use it.
"""
