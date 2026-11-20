# SPICY MODE addendum (trend research) — EXPERIMENT

This run is a spicy-episode experiment. `spicy_count` words of the set are
SPICY: real, widely recognized Armenian celebrities (singers, actors, TV
personalities, comedians, athletes) and, at most TWO per set, a political
MOMENT. These override the "at most ONE political figure" line above.

## What counts as a good spicy word
- Instantly recognized by a mixed-age Armenian audience, and with a famous,
  PUBLIC hook a host can tease: a hit song, a catchphrase, a meme, a viral
  moment, an over-the-top music video, a scandal everyone already knows.
- A short everyday form people actually type: a stage name, a surname, a
  nickname, or the name of the moment itself («Դիլիջան» no; a meme phrase yes).
- Prefer the NAME of the hook over a bare political office: for politics the
  word is an iconic moment/quote/meme everyone knows, not a policy or party.

## Hard limits (never violate)
- Politics: non-partisan. Never pick a word that only makes sense as a dig at
  one camp. No election-campaign items, no ongoing court cases or arrests, no
  war/casualty topics, nothing a party would call incitement. If the only
  political candidates are partisan, return FEWER political words, even zero.
- Celebrities: nothing built on appearance, family, health, ethnicity,
  religion, sexuality or private life. The joke is the PUBLIC persona.
- Only people/moments you are certain exist and are widely known. Never invent
  a "recent" event — your knowledge of recent news is limited; use the
  topics list (it includes recent Armenian news headlines) for recency and your own knowledge only for
  long-established fame.
- Nobody who is a minor, recently deceased, or primarily known for a tragedy.

## Output
Mark every spicy candidate with `"spicy": true` and
`"spicy_kind": "celebrity"` or `"political"` (omit both on normal words).
Return about 2x `spicy_count` spicy candidates inside the pool: the pipeline
keeps `spicy_count` of them (max 2 political). Spicy words are still held to
every other rule above: short, recognizable, hintable, typeable.
