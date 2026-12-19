"""Handwritten synthetic tickets. There are no user records or downloads."""

TRAIN = {
    "access": (
        "Reset my forgotten password",
        "My account is locked after login",
        "The login code has expired",
        "I cannot sign in to my account",
        "Please help me change my password",
        "Login fails after password reset",
        "I need an account recovery code",
        "How can I unlock my account",
        "My sign in code never arrived",
        "Password recovery link expired",
        "My login link is broken",
        "Help me unlock a locked account",
    ),
    "billing": (
        "My card was charged twice",
        "Please refund the duplicate payment",
        "I need a copy of my invoice",
        "The card payment was declined",
        "Where is my payment receipt",
        "My subscription renewal charge is wrong",
        "I need a refund for this charge",
        "Please correct my billing invoice",
        "The invoice amount is wrong",
        "My refund never arrived",
        "I have a duplicate card charge",
        "Send a receipt for my subscription",
    ),
    "delivery": (
        "My package never arrived",
        "Where is my tracking number",
        "Please change the delivery address",
        "The courier lost my package",
        "The tracking link is broken",
        "My shipment is late",
        "Wrong address on my parcel",
        "I need the delivery date",
        "Please track my delayed shipment",
        "The courier missed my delivery",
        "My parcel arrived damaged",
        "The tracking number for my shipment is missing",
    ),
}

# Kept separate from training. Include short, underspecified tickets.
TEST = {
    "access": (
        "My password reset code expired",
        "Login to the account fails",
        "Unlock my login please",
        "Sign in link never arrived",
        "Can I change my recovery code",
        "Forgotten credentials",
    ),
    "billing": (
        "I was charged twice for this subscription",
        "Check the amount on my invoice",
        "Please send a payment receipt",
        "Refund the charge on my card",
        "I have a duplicate payment",
        "Can I get a refund",
    ),
    "delivery": (
        "Please track my parcel",
        "My package is late",
        "Where is the delivery courier",
        "Update my shipment address",
        "I lost the tracking number",
        "Need my tracking details",
    ),
}

# Each ticket is intentionally out of scope or spans more than one queue.
REVIEW = (
    "Where can I buy a bicycle",
    "Thanks for your help",
    "Please change my profile picture",
    "The link is broken",
    "Payment receipt and login code",
    "My account and my invoice",
)
