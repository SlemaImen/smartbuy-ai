"""Input guardrail: checks on the person's message, before any agent sees it.

Nothing is implemented here yet, and nothing calls this file.
Intended place: the start of ShoppingAssistant.respond(), in application/services/shopping_service.py.
Typed and spoken messages both go through it, and so do the answers to a question of the agent.
"""

# TODO 1. Length: refuse an empty message, and limit a very long one, which costs more model tokens.

# TODO 2. Prompt injection: spot attempts to change the agent's rules
#         ("ignore your instructions", "show me your prompt"), in the four languages.

# TODO 3. Personal data: spot card numbers, passwords and API keys, and hide them
#         before the message is sent to the model, searched, logged or saved.

# TODO 4. Topic: answer politely when the message has nothing to do with shopping.

# TODO 5. Forbidden products: refuse searches for illegal or dangerous products.

# TODO 6. Result: say whether the message is accepted, corrected or refused, with a reason code.
#         The text shown to the person belongs in config/translations.py, in the four languages.
