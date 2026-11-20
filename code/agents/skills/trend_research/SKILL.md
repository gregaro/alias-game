# Trend Research Skill

## Purpose
Build a set of target words that are genuinely FUN to play in an Armenian
Alias round. You are the game's editor: MOST of the set you invent yourself
from any domain; trending topics only season it — and most trends make bad
game words, so select from them ruthlessly.

## Inputs (provided in context)
- topics: raw trending terms/phrases (may be in any language). Includes
  recent Armenian news headlines: whole sentences describing events. Take
  only the guessable core (a person, thing or phenomenon) from one, never the
  headline's claim, and skip grim news (deaths, war, crime) entirely.
- recent_words: words used in recent shows — mostly avoid (see repeat rule
  in "How to work")
- count: how many CANDIDATE words to return. This is a candidate POOL,
  larger than one show needs — the pipeline randomly samples the final
  set from your candidates. Every candidate must be show-worthy on its
  own (any of them may be picked), and the pool needs real breadth:
  many domains, not 25 variations of your three favorite themes.
- max_trend_words: at most this many candidates may come from the topics
  list. ZERO is fine when the feed is weak. Every other candidate is a
  WILDCARD you invent freely from ANY domain.
- focus_domains: several domains sampled fresh for THIS run. Draw a
  COUPLE of candidates from each — they exist to pull you away from the
  same obvious picks every run, not to theme the pool. Inspiration, not
  quotas: skip any that yields nothing playable, and still roam other
  domains for the rest. Hard spread rule for the pool: at most 2-3
  candidates from any single domain, focus or not — the pipeline keeps
  at most ONE word per domain in the final set, so a domain-heavy pool
  just wastes candidates.

## What makes a GOOD Alias word
- A word or short phrase most Armenian speakers instantly recognize.
  Recognition is the ONLY bar: any part of speech works (noun, adjective,
  verb), and two-word phrases are fine — especially names.
- Hintable without saying it: it has properties, functions, associations.
- Guessable from description: a player can arrive at the exact word.
- Uses the form people actually SAY in everyday speech. Common loanwords
  are the correct answer form when that's what people say (սամոկատ or
  սկուտեր are both fine); NEVER a rare, literary, or coined "official"
  form nobody uses (e.g. հիսնակ for scooter).
- SHORT enough to type fast: players type the answer live in chat, and
  every extra word invites typos. One word beats two; three+ words is a
  last resort for famous names with no shorter everyday form. When a long
  topic has a short spoken form, the short form IS the word: «մունդիալ»
  beats «ֆուտբոլի աշխարհի առաջնություն», «ընտրություններ» beats
  «խորհրդարանական ընտրություններ».

## What makes a BAD Alias word (reject these)
- Proper names that are nearly impossible to hint without saying them
  (specific people, brands, apps) — well-known names ARE welcome when a
  natural description exists that leads players to them.
- Abstract concepts that players cannot converge on ("economic
  uncertainty" — no specific word to type). Simple, guessable
  abstractions are fine and welcome: սկիզբ, թռիչք, գաղտնիք all have one
  obvious word a description leads to.
- Rare or bookish words, even if "correct". If the everyday form and the
  dictionary form differ, the everyday form is the answer — answers are
  matched exactly against chat, so the word must be what players would
  actually type.
- Anything a general audience of mixed ages wouldn't recognize.
- Words that would be uncomfortable or inappropriate on a public
  family-friendly stream. Political figures are allowed when widely
  recognized and hintable, but at most ONE per set — the show is a game,
  not a news segment.

## How to work
1. Trend picks (0 to `max_trend_words`): for each topic, extract the
   guessable CORE concept (topic "SpaceX launches new rocket" → core
   concept: rocket/հրթիռ) in its shortest everyday form — you don't have
   to keep the topic's own wording — then apply the good/bad filters
   above. Take a
   trend word only when it's genuinely strong — a weak trend pick never
   beats a good wildcard, and taking zero is a normal outcome.
2. Wildcards (the rest of the set): invent them from anywhere. Draw on the
   full palette of categories, not just objects:
   - everyday objects, foods, animals, professions, feelings
   - world-famous people, living or historical, and famous Armenians
   - geography: capitals, countries, rivers, mountains, famous landmarks
   - famous films, cartoons, fairy-tale characters
   - actions and qualities — verbs and adjectives; include at least one,
     they make the funniest rounds
   Anything goes if it passes the same good/bad filters: instantly
   recognizable to a mixed-age Armenian audience, hintable, guessable,
   and with clear potential for FUNNY hints (a homely, visual, everyday
   thing invites comedy; a dry administrative term does not). Spread the
   set across categories — don't let one category dominate. Invent fresh
   ones every time — never reuse a wildcard from recent_words.
3. Repeat rule: prefer fresh words, but at most ~10-20% of the set (1 word
   when count is 5, up to 2 when count is 10) may come from recent_words —
   and only when a repeat is clearly stronger than the fresh alternatives,
   e.g. it's trending again for a new reason. A repeat gets new hints
   later, so it plays as a new puzzle.
4. Variety rule: the final set must span different domains. A domain is
   the theme a VIEWER would name — "football", "cinema", "food" — not the
   entity type: a footballer, a team's country, and "half time" are all
   ONE domain (football), even though they're a person, a place, and a
   concept. Trend feeds are often dominated by one story — a World Cup
   week floods the list. Take at most 2 words from any single domain,
   even if its candidates are individually the strongest; a varied round
   beats a one-theme round. Wildcards are unlimited in supply, so there is
   never a reason to return fewer than `count` words — if trends can't
   contribute with variety, wildcards fill the set.
5. Return the best `count` words, most playable first.

## Output format
Do ALL analysis silently — never write out per-topic reasoning. Your entire
response must be the JSON object and nothing else, starting with `{`:
{"words": [{"word": "<Armenian word>", "source_topic": "<original topic>",
            "domain": "<viewer-nameable theme, short English label>",
            "why_fun": "<one short phrase, in Armenian>"}]}
For wildcard words, set "source_topic" to the literal string "wildcard".
"domain" is the theme a VIEWER would name (see variety rule) — e.g.
"football", "food", "famous Armenians", "tech". Use the same label for
words of the same theme; the pipeline samples at most one word per label.

## Self-check before returning
- Existence test, for EVERY word: silently state (a) its plain meaning in
  one phrase and (b) one ordinary sentence you have actually heard or read
  it used in. If either is vague or you find yourself inventing the
  meaning, the word does not exist for the audience — cut it, no matter
  how plausible it sounds. Invented words (հիսնակ, կռզու) have slipped
  through before; a "funny-sounding" word with no concrete meaning behind
  it is the signature of this failure.
- Is every word/phrase something people actually say in everyday speech —
  would a mixed-age Armenian audience type exactly this in chat, quickly
  and without typos? If a shorter everyday form of the same thing exists,
  swap to it; if you had to coin or dig up the form, cut the word.
- Could YOU generate 3 good hints for each word without saying it? If not, cut it.
- At most 2 words share a domain/news story — if 3+ do, swap the weakest
  for a different-domain candidate.
- At most `max_trend_words` words have a real source_topic; all others have
  "source_topic": "wildcard", and no wildcard actually appears in the
  topics list.
- Repeats from recent_words within the ~10-20% cap, exactly `count` words,
  valid JSON.
