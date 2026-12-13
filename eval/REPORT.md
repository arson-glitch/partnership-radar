# How good is the extractor?

**In short:** on 40 test articles, all 18 partnerships it kept were right, but it found only 18 of
the 23 in the answer key. Most of what it missed was background detail, not the main news. The test
is small, so treat these as early numbers.

## Where the answer key came from

The labels were **drafted by a model and spot-checked by a person**. They were not written by hand.

1. Articles were picked at random from three groups: 16 where the extractor kept something, 10 it
   read without keeping anything, and 14 it screened out. Articles used to tune the prompts were
   left out.
2. Claude Opus 5.5, a stronger model than the extractor, labelled all 40 from a
   [written guide](labelling-guide.md). It saw only each article's title and text, never the
   extractor's answers or prompt.
3. A person checked ten of the 40, picked at random, against the article text. They **agreed with
   9 of 10**. The tenth was corrected before scoring: the article mentioned a Pharrell Williams
   trainer but never said Adidas had partnered with him. No other label rested on a hint like that.

The checks are in [audit.json](audit.json) and the corrected key is in [gold.json](gold.json).

## Results

| Measure | Count | Score | Likely range (95%) |
| --- | --- | --- | --- |
| Precision: kept partnerships that are right | 18 of 18 | 100% | 82% to 100% |
| Recall: real partnerships that were found | 18 of 23 | 78% | 58% to 90% |
| Brand correct | 18 of 18 | 100% | 82% to 100% |
| Talent correct | 18 of 18 | 100% | 82% to 100% |
| Type correct | 17 of 18 | 94% | 74% to 99% |
| Category correct | 17 of 18 | 94% | 74% to 99% |
| Date confirmed by the human check | 8 of 10 | 80% | 49% to 94% |
| Labels the human check agreed with | 9 of 10 | 90% | 60% to 98% |

"Likely range" is how far the true figure could be from the score, given so few examples. Brand and
talent score 100% because a partnership counts as found only when both names match. Small
differences such as "Dior" and "Dior Backstage" are accepted.

Dates come from the press feed, not from a model, so only the human check tests them. Of the two not
confirmed, one was marked "can't tell". The other was marked wrong, but that page shows the same
date we stored, 30 November 2026.

## What it missed

| Missed | Why it is a hard case |
| --- | --- |
| Rihanna, Dior J'adore | A 2024 role mentioned as background. Her new Lady Dior campaign was found |
| Coco Gauff, New Balance | The article names Miu Miu and New Balance together. Only Miu Miu was kept |
| Vicky Pattison, Just Eat | A joint promotion with DFS. Only DFS was kept |
| Neil Perry, Qantas | A chef's menu for an airport lounge |
| Yannick Alléno, Louis Vuitton | A chef's menu for an airport lounge |

### A rule made after scoring

The first score was 18 of 27 (67%). Four of the misses came from one sentence in an article about
Mango, listing model Max Knott's "recent advertising work" for Christian Louboutin, Carolina
Herrera, BOSS Underwear and Mytheresa. After seeing the score, the human reviewer ruled that a list
of past work given as career background is not a partnership, so those four left the answer key.
That raised recall to 18 of 23 (78%). The extractor had been told from the start to leave out such
background, but the rule was still settled after the result was known.

## What it got wrong

- **Carolina Herrera and Valentin Humbroich:** recorded as a campaign, labelled as an ambassador.
  The article calls him the face of the fragrance and also announces a campaign.
- **Nike and Melitta Baumeister:** recorded as sport, labelled as fashion.

## Cost

Screening and reading cost **$0.0017 an article**: $2.34 for 1,358 articles, at list prices. That
leaves out building the system: a discarded first run ($0.20), prompt trials ($0.27) and this answer
key ($0.29).

## What these numbers do not show

- **They do not prove it never invents a partnership.** Eighteen right out of 18 still allows for a
  true error rate of up to about 18%. That is why a person approves every digest.
- **Recall in everyday use is uncertain.** The test holds far more partnerships than normal news.
  One of the 10 articles read without keeping anything hid a missed partnership, and that group has
  221 articles. None of the 14 screened-out articles did, but that group has 1,020.
- **Only ten labels were checked by a person**, covering 4 of the 18 correct partnerships. The
  labeller and the extractor both use Anthropic models, so they may share blind spots.
- **Some test articles are not fully new.** Of the 40, 24 come from the collection whose first
  results shaped the extractor's rules, though none was used in the prompt trials.
- **They cover only what the sources publish**, not partnerships those sources never reported.
- **New, ongoing or ending, and agency names, were not scored.**

## Run it yourself

```bash
uv run radar evaluate
```

This needs no keys. It reads the answer key and the extractor's saved answers from this folder.
