
<!-- iamhoi -->
# Social posts - Hoi aka Hoiboy

Paste-ready social copy for AGIT feature #1, one labelled block per channel. This file does not
publish (it is a Hugo bundle resource, not a page): `agit-ops/scripts/agit_social_post.py` reads it.

Post native. Social platforms downrank posts with a link in the body, and for the
community, shares matter more than clicks to hoiboy.uk (that traffic comes on its
own). So the Source link goes in the first comment, never in the post body.

**TWO copy types, never the full story.** The full story lives on the feature page
and the link to it goes in the first comment. What goes out is one of two types,
and a channel's own character cap decides which one it takes:

| Type | Channels | Cap |
|---|---|---|
| **summary** | Facebook Page, Instagram, LinkedIn Group, Facebook Group, Substack | 63206 / 2200 / 3000 |
| **super short summary** | Bluesky, X | 300 / 280 |

A cap is a CEILING for one bucket, never a TARGET for all of them. Each copy fence
below is labelled with its type and its exact length, and `agit_social_post.py`
refuses to post on any mismatch.

**The first comment is not optional.** The copy ends "See comment for full story.",
which is a promise only the Source comment keeps. It goes out with the post on the
Facebook Page, Instagram, Bluesky, X and Threads. The two groups and Substack carry
the link in the post instead.

Every string below sits in a fenced block, so the markdownlint pre-commit hook
cannot reword post copy. All copy is derived from the approved wording of the
feature page and adds no claim that is not already on it.

## Pictures and video: which file goes where

The two pictures sit in this folder beside this file. They are different shapes on
purpose (see the design spec in `agit-featured/SKILL.md`), so they are not
interchangeable. The video is in the feature's Drive folder.

| File | Size | Use it on |
|---|---|---|
| `share-card.png` | 1200x630, landscape | Facebook Page, Bluesky, LinkedIn Group, Facebook Group |
| `hero.jpg` | 1080x1350, portrait | Instagram ONLY (it rejects a post with no picture) |
| `video-9x16.mp4` | 1080x1920, portrait | TikTok, YouTube, X, Threads, Substack, Hoi's own Facebook and LinkedIn |

The raw submission photo is never used anywhere. These files are generated artwork.

Feature link (the Source, used in the first comment on every post):

```text
https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/
```

Hashtag core set:

```text
#AsiansInTech #GingersInTech #AGIT #DataCentre #Automation
```

### Video

`video-9x16.mp4`, made by `agit-ops/scripts/agit_feature_video.py` from the photo and these three
lines (the member's own words, cut from the page).

```text
I grew up in Birmingham, and my best mate growing up was a ginger.
I started tinkering with tech when I was 7, and it never left me.
I started out a bottled-up introvert. I'm more of an open book now.
```

## Queued to every place at once

`agit_social_post.py` queues these to every place in `agit-ops/social/social-harness.toml`. An app
with no block of its own takes another's: Threads takes X's, TikTok and YouTube take Instagram's
without its line about the comment, Hoi's own LinkedIn and Facebook take the two groups'.

### Facebook Page

**Image:** `share-card.png` (1200x630 landscape).

Post (summary, 1007 chars):

```text
Meet Hoi!

First feature on Asians & Gingers in Tech, so I went first.

Eight years at Canonical, the company behind Ubuntu. My title said Data Centre Engineer the whole time, but the role outgrew the title almost straight away: infrastructure architect, procurement lead, project manager and data centre manager, running the sites largely on my own for years. I designed and rolled out Canonical's cloud data centres across London, Boston and Taipei.

One year we had a two week sprint in Malta and the entire equipment shipment got sent to the US by mistake, then ended up in Kabul. We only found out on the setup weekend, two days before 500+ engineers started landing. Armed with two credit cards, me and Gareth bootstrapped the whole setup by hand out of a hotel room.

Nobody threw a party for any of it. The work just spoke for itself, even when the title didn't. That is usually how it goes for the quiet ones.

See comment for full story.

#AsiansInTech #GingersInTech #AGIT #DataCentre #Automation
```

First comment:

```text
Source: https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/
```

### Instagram

**Image:** `hero.jpg` (1080x1350 portrait).

Caption (summary, 1007 chars):

```text
Meet Hoi!

First feature on Asians & Gingers in Tech, so I went first.

Eight years at Canonical, the company behind Ubuntu. My title said Data Centre Engineer the whole time, but the role outgrew the title almost straight away: infrastructure architect, procurement lead, project manager and data centre manager, running the sites largely on my own for years. I designed and rolled out Canonical's cloud data centres across London, Boston and Taipei.

One year we had a two week sprint in Malta and the entire equipment shipment got sent to the US by mistake, then ended up in Kabul. We only found out on the setup weekend, two days before 500+ engineers started landing. Armed with two credit cards, me and Gareth bootstrapped the whole setup by hand out of a hotel room.

Nobody threw a party for any of it. The work just spoke for itself, even when the title didn't. That is usually how it goes for the quiet ones.

See comment for full story.

#AsiansInTech #GingersInTech #AGIT #DataCentre #Automation
```

First comment:

```text
Source: https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/
```

### Bluesky

**Image:** `share-card.png` (1200x630 landscape).

The super short summary, inside Bluesky's 300-character cap.

Post (super short, 254 chars):

```text
Meet Hoi!

First feature on Asians & Gingers in Tech, so I went first. 8 years quietly building Canonical's cloud data centres, and a Malta sprint where our kit ended up in Kabul. See comment for full story. #AsiansInTech #GingersInTech #AGIT #DataCentre
```

First comment:

```text
Source: https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/
```

### X

The video. The super short summary: 280 characters including the hashtags.

Post (super short, 254 chars):

```text
Meet Hoi!

First feature on Asians & Gingers in Tech, so I went first. 8 years quietly building Canonical's cloud data centres, and a Malta sprint where our kit ended up in Kabul. See comment for full story. #AsiansInTech #GingersInTech #AGIT #DataCentre
```

First comment:

```text
Source: https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/
```

### Substack

The video. The summary, as a Note and never an issue of the newsletter, with the Source inline.
Substack publishes no Note character limit, so the length gate does not apply.

Post (summary, 1071 chars):

```text
Meet Hoi!

First feature on Asians & Gingers in Tech, so I went first.

Eight years at Canonical, the company behind Ubuntu. My title said Data Centre Engineer the whole time, but the role outgrew the title almost straight away: infrastructure architect, procurement lead, project manager and data centre manager, running the sites largely on my own for years. I designed and rolled out Canonical's cloud data centres across London, Boston and Taipei.

One year we had a two week sprint in Malta and the entire equipment shipment got sent to the US by mistake, then ended up in Kabul. We only found out on the setup weekend, two days before 500+ engineers started landing. Armed with two credit cards, me and Gareth bootstrapped the whole setup by hand out of a hotel room.

Nobody threw a party for any of it. The work just spoke for itself, even when the title didn't. That is usually how it goes for the quiet ones.

Full story: https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/

#AsiansInTech #GingersInTech #AGIT #DataCentre #Automation
```

## By hand

No posting API and no phone flow. Meetup is not a feature channel: it is the events surface.

### LinkedIn Group

**Image:** `share-card.png` (1200x630 landscape).

The summary, inside LinkedIn's 3000-character cap, with the Source inline.

Post (summary, 1071 chars):

```text
Meet Hoi!

First feature on Asians & Gingers in Tech, so I went first.

Eight years at Canonical, the company behind Ubuntu. My title said Data Centre Engineer the whole time, but the role outgrew the title almost straight away: infrastructure architect, procurement lead, project manager and data centre manager, running the sites largely on my own for years. I designed and rolled out Canonical's cloud data centres across London, Boston and Taipei.

One year we had a two week sprint in Malta and the entire equipment shipment got sent to the US by mistake, then ended up in Kabul. We only found out on the setup weekend, two days before 500+ engineers started landing. Armed with two credit cards, me and Gareth bootstrapped the whole setup by hand out of a hotel room.

Nobody threw a party for any of it. The work just spoke for itself, even when the title didn't. That is usually how it goes for the quiet ones.

Full story: https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/

#AsiansInTech #GingersInTech #AGIT #DataCentre #Automation
```

### Facebook Group

**Image:** `share-card.png` (1200x630 landscape).

The summary, inside Facebook's 63206-character cap, with the Source inline.

Post (summary, 1071 chars):

```text
Meet Hoi!

First feature on Asians & Gingers in Tech, so I went first.

Eight years at Canonical, the company behind Ubuntu. My title said Data Centre Engineer the whole time, but the role outgrew the title almost straight away: infrastructure architect, procurement lead, project manager and data centre manager, running the sites largely on my own for years. I designed and rolled out Canonical's cloud data centres across London, Boston and Taipei.

One year we had a two week sprint in Malta and the entire equipment shipment got sent to the US by mistake, then ended up in Kabul. We only found out on the setup weekend, two days before 500+ engineers started landing. Armed with two credit cards, me and Gareth bootstrapped the whole setup by hand out of a hotel room.

Nobody threw a party for any of it. The work just spoke for itself, even when the title didn't. That is usually how it goes for the quiet ones.

Full story: https://hoiboy.uk/community/agit-featured/1-hoi-aka-hoiboy-ai-product-engineer/

#AsiansInTech #GingersInTech #AGIT #DataCentre #Automation
```
<!-- iamhoiend -->
