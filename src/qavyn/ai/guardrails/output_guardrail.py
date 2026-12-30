"""Output guardrail: checks on the agent's reply, before the person sees or hears it.

Nothing is implemented here yet, and nothing calls this file.
Intended place: ShoppingAssistant._finish(), in application/services/shopping_service.py.
Today's check of the text written by the model is in application/services/advice.py.
"""

# TODO 1. Facts: every price, product and seller named in the reply must exist in the search results.

# TODO 2. Links: keep only the addresses that come from the search results.

# TODO 3. Secrets: never show an API key, the agents' instructions or a technical error.

# TODO 4. Promises: never claim that an order is placed or paid when it is not;
#         payment always happens on the seller's site.

# TODO 5. Content: block insulting, dangerous or illegal text.

# TODO 6. Language: the reply must be in the language chosen by the person.

# TODO 7. Result: say whether the reply is accepted, corrected or replaced by a safe message.
#         That message belongs in config/translations.py, in the four languages.
