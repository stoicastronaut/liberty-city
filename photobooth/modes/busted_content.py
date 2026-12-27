"""Offline content for the Busted! party-crime mode.

The wanted level is part of each crime definition so a random draw can never
accidentally pair a description with an unrelated severity.
"""

POSES = (
    "Look like you just got caught.",
    "Pretend you're completely innocent.",
    "Give us your most intimidating stare.",
    "Look like you regret everything.",
    "Act like your lawyer is on the way.",
    "Show us your worst passport face.",
)


def _crime(description: str, wanted_level: int) -> dict:
    return {"crime": description, "wanted_level": wanted_level}


# Keep the supplied examples verbatim, then add plenty of local, offline variety.
CRIMES = (
    _crime("Double-dipping the nachos", 1),
    _crime("Taking 47 selfies in the bathroom", 2),
    _crime("Leaving the party without saying goodbye", 2),
    _crime("Texting an ex after midnight", 3),
    _crime("Kidnapping the Bluetooth speaker", 3),
    _crime("Financial fraud involving the group dinner bill", 4),
    _crime("Premeditated destruction of the dance floor", 4),
    _crime("Organising an illegal afterparty", 5),
    _crime("Attempting to bring 2026 problems into 2027", 5),
    _crime("Grand theft of the last slice of pizza.", 3),
    _crime("Replacing the aux cord without asking", 2),
    _crime("Playing the same song on repeat", 1),
    _crime("Skipping every slow song", 2),
    _crime("Dancing on the furniture", 4),
    _crime("Starting a conga line in the kitchen", 2),
    _crime("Hiding the host's shoes", 2),
    _crime("Eating the ceremonial party cake", 3),
    _crime("Using the good glasses for a science experiment", 3),
    _crime("Starting a pillow fight after midnight", 3),
    _crime("Filming a dramatic exit and returning immediately", 2),
    _crime("Pretending to be the DJ", 3),
    _crime("Requesting a song that everyone hates", 2),
    _crime("Starting a rumor about the host's cat", 3),
    _crime("Stealing the party hat collection", 2),
    _crime("Organising an unauthorised limbo contest", 2),
    _crime("Bringing a kazoo to a silent disco", 3),
    _crime("Crashing the photo booth with a group of strangers", 2),
    _crime("Taking the last dumpling", 1),
    _crime("Double-booking the bathroom queue", 1),
    _crime("Starting a food fight with the canapés", 4),
    _crime("Using the fire extinguisher as a party prop", 5),
    _crime("Locking the host out of their own party", 4),
    _crime("Selling tickets to the living room", 4),
    _crime("Starting a book club during the countdown", 1),
    _crime("Replacing all the music with dial-up noises", 3),
    _crime("Issuing a formal noise complaint against yourself", 2),
    _crime("Wearing socks with sandals to a formal party", 1),
    _crime("Bringing a disco ball to a library", 2),
    _crime("Starting a flash mob in the snack queue", 3),
    _crime("Stealing the spotlight from the countdown", 2),
    _crime("Hosting an unsanctioned awards ceremony", 2),
    _crime("Giving the cake a speech", 1),
    _crime("Starting a conga line through the buffet", 3),
    _crime("Using the punch bowl as a swimming pool", 4),
    _crime("Starting a wrestling match over the last chair", 3),
    _crime("Replacing the host's speech with a magic trick", 2),
    _crime("Bringing 2026 confetti into 2027", 4),
    _crime("Starting a political debate at midnight", 3),
    _crime("Stealing the microphone for a karaoke audition", 3),
    _crime("Organising a secret snack heist", 2),
    _crime("Dancing during the national anthem", 3),
    _crime("Teaching the houseplant to dance", 1),
    _crime("Starting a stampede for the final slice", 3),
    _crime("Using the guest book as a napkin", 1),
    _crime("Starting an impromptu parade around the table", 2),
    _crime("Bringing a goat to the formal dinner", 4),
    _crime("Replacing the countdown with a cooking show", 2),
    _crime("Starting a pillow-based border dispute", 3),
    _crime("Giving everyone a mandatory nickname", 2),
    _crime("Stealing the last party cracker", 1),
    _crime("Starting a dance-off with the furniture", 3),
    _crime("Using the smoke machine indoors without permission", 4),
    _crime("Hiding all the left shoes", 2),
    _crime("Starting a competitive nap during the party", 1),
    _crime("Replacing the punch with suspiciously blue punch", 3),
    _crime("Crashing the host's speech with a trombone", 3),
    _crime("Starting an unlicensed tour guide service", 2),
    _crime("Stealing the party's entire supply of glitter", 2),
    _crime("Starting a food critic convention at the buffet", 2),
    _crime("Replacing all the chairs with pool noodles", 3),
    _crime("Starting a midnight laundromat rave", 4),
    _crime("Teaching the dog to DJ", 3),
    _crime("Starting a competitive gift-wrap race", 2),
    _crime("Using the ceiling as a dance floor", 5),
)

SENTENCES = (
    "Three mandatory shots of water.",
    "Lifetime ban from controlling the music.",
    "Five years of assembling IKEA furniture.",
    "Community service as the designated photographer.",
    "Mandatory dance battle with another suspect.",
    "Immediate deportation to the dance floor.",
    "Mandatory karaoke until 3 AM.",
    "A lifetime supply of awkward small talk.",
    "Community service as the official confetti sweeper.",
    "Five years of listening to everyone else's playlists.",
    "Immediate enrollment in a beginner's limbo class.",
    "A formal apology to every houseplant at the party.",
)

# Public aliases make the content easy to consume from integrations and tests.
CRIME_DATABASE = CRIMES
RANDOM_POSES = POSES
RANDOM_SENTENCES = SENTENCES

MIN_BAIL = 100
MAX_BAIL = 99_999
