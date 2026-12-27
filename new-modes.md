# Liberty City Photo Booth — New Modes

I'd make all three feel like different experiences within the same **Liberty City New Year's Eve universe**, keeping the existing visual identity while giving each mode its own personality.

That would give us six modes in total.

| Mode | Experience |
|---|---|
| Which GTA character are you? | Character matching |
| Classic Photo Booth | Three-photo collage |
| Frames | Decorative photographs |
| **Busted!** | Comedy mugshot |
| **GIF Booth** | Animated memories |
| **2027 Predictions** | Personalised fortune telling |

---

## 1. 🚔 Busted!

Guests get arrested by the fictional Liberty City Police Department for committing ridiculous party-related crimes.

### User flow

1. Select **Busted!**
2. A police-themed introduction appears.
3. The guest receives a random instruction.
4. A three-second countdown begins with a live camera preview.
5. The camera captures their mugshot.
6. A police report appears with their photograph and randomly generated criminal record.

### Random pose instructions

- Look like you just got caught.
- Pretend you're completely innocent.
- Give us your most intimidating stare.
- Look like you regret everything.
- Act like your lawyer is on the way.
- Show us your worst passport face.

### Result screen

```text
╔══════════════════════════════════════════════╗
║       LIBERTY CITY POLICE DEPARTMENT        ║
║              CRIMINAL RECORD                ║
╠══════════════════════╦═══════════════════════╣
║                      ║ CASE #2027-0042       ║
║                      ║                       ║
║                      ║ WANTED LEVEL          ║
║       MUGSHOT        ║ ★★★★☆                 ║
║                      ║                       ║
║                      ║ BAIL                  ║
║                      ║ €69,420               ║
║                      ║                       ║
╠══════════════════════╩═══════════════════════╣
║ CHARGES                                      ║
║ Grand theft of the last slice of pizza.     ║
║                                             ║
║ SENTENCE                                    ║
║ Mandatory karaoke until 3 AM.               ║
║                               [ BUSTED! ]   ║
╚══════════════════════════════════════════════╝
```

### Random crime database

I'd include at least 60 different crimes.

| Crime | Wanted level |
|---|---|
| Double-dipping the nachos | ★☆☆☆☆ |
| Taking 47 selfies in the bathroom | ★★☆☆☆ |
| Leaving the party without saying goodbye | ★★☆☆☆ |
| Texting an ex after midnight | ★★★☆☆ |
| Kidnapping the Bluetooth speaker | ★★★☆☆ |
| Financial fraud involving the group dinner bill | ★★★★☆ |
| Premeditated destruction of the dance floor | ★★★★☆ |
| Organising an illegal afterparty | ★★★★★ |
| Attempting to bring 2026 problems into 2027 | ★★★★★ |

### Random sentences

- Three mandatory shots of water.
- Lifetime ban from controlling the music.
- Five years of assembling IKEA furniture.
- Community service as the designated photographer.
- Mandatory dance battle with another suspect.
- Immediate deportation to the dance floor.

### Visual direction

- Dark navy police department aesthetic.
- Red and blue emergency lighting.
- Height measurement lines behind the photograph.
- Typewriter-style typography.
- Slightly desaturated mugshot.
- Large, distressed red **BUSTED!** stamp.
- Warm white paper texture for the criminal record.

### Technical requirements

- One photograph per session.
- Randomised crimes, sentences and bail amounts.
- Wanted level associated with crime severity.
- Unique case number.
- Generate and save the complete criminal record as a JPEG using Pillow.
- Preserve the original photograph separately.

### Storage

```text
data/photos/busted/
data/photos/busted/records/
```

| Difficulty | Party potential |
|---|---|
| Easy–medium | 10/10 |

---

## 2. 🎬 GIF Booth

Guests record a short looping animation of themselves doing something ridiculous.

This would be particularly fun for couples and groups.

### User flow

1. Select **GIF Booth**.
2. Choose the animation style.
3. Receive a random movement challenge.
4. Three-second countdown with live preview.
5. Record approximately three seconds of movement.
6. Display the looping animation automatically.
7. Save the GIF.

### Animation styles

| Style | Behaviour |
|---|---|
| **Boomerang** | Plays forward and then backwards continuously. |
| **Classic GIF** | Plays the recording repeatedly from beginning to end. |
| **Fast Forward** | Plays the recording at double speed. |

I'd make Boomerang the default.

### Random movement challenges

- Celebrate like you've just won the lottery.
- Throw an imaginary stack of money.
- Dance like nobody's watching.
- Recreate a dramatic soap opera scene.
- Give us your slow-motion explosion reaction.
- Blow a kiss to your future self.
- Pretend the floor is lava.
- Celebrate the arrival of 2027.
- Perform your most embarrassing dance move.

### Recording screen

```text
┌──────────────────────────────────────────────┐
│  ● REC                              00:02.4  │
│                                              │
│                                              │
│                                              │
│              LIVE CAMERA FEED                │
│                                              │
│                                              │
│                                              │
│  ████████████████████░░░░░░░░░░░░░░░░░░░░░  │
│                                              │
│             KEEP MOVING!                     │
└──────────────────────────────────────────────┘
```

### Result screen

- Large, continuously looping animation.
- Subtle Liberty City branding.
- Optional **NYE 2027** overlay.
- **Record again** button.
- **Done** button.
- Automatic reset for the next guest.

### Visual direction

- Retro camcorder aesthetic.
- Recording indicators.
- Neon pink and electric blue accents.
- Timecode and progress bar.
- Subtle VHS-inspired details.
- A clean animation without recording controls burned into the saved GIF.

### Technical requirements

I'd optimise this specifically for the Raspberry Pi 5.

| Parameter | Proposed value |
|---|---|
| Recording duration | 3 seconds |
| Capture rate | 12 FPS |
| Captured frames | 36 |
| GIF resolution | 640 × 360 |
| Boomerang playback | Approximately 6 seconds |
| Loop count | Infinite |
| Encoding | Pillow or FFmpeg |
| Audio | None |

The important implementation detail is to reuse the existing camera pipeline. Recording should sample frames from the live feed without repeatedly starting and stopping the camera.

GIF encoding should happen in the background so the touchscreen remains responsive.

### Storage

```text
data/photos/gif-booth/gifs/
data/photos/gif-booth/thumbnails/
```

| Difficulty | Party potential |
|---|---|
| Medium–high | 10/10 |

---

## 3. 🔮 2027 Predictions

A mysterious fortune teller analyses your photograph and reveals what 2027 has in store for you.

Everything can be randomly generated from a curated local database. No external AI service is necessary.

### User flow

1. Select **2027 Predictions**.
2. A mystical introduction appears.
3. The guest is instructed to look into the camera.
4. Three-second countdown.
5. Capture the photograph.
6. A short fortune-telling sequence builds anticipation.
7. Reveal the guest's personalised 2027 forecast.

### Introduction

> **What does 2027 hold for you?**
>
> Look into the camera.
>
> The universe has something to tell you.

### Fortune-telling sequence

A two- or three-second theatrical sequence with changing messages.

- Consulting the stars...
- Checking your questionable decisions...
- Calculating your financial destiny...
- Negotiating with the universe...
- Your future is ready.

### Result screen

```text
╔══════════════════════════════════════════════╗
║              YOUR 2027 FORECAST             ║
║                     ✦                        ║
║                                              ║
║              [ YOUR PHOTO ]                 ║
║                                              ║
║          THE CHAOTIC MILLIONAIRE             ║
║                                              ║
║  LOVE          ████████░░  82%               ║
║  MONEY         █████████░  94%               ║
║  LUCK          ██████░░░░  63%               ║
║  DRAMA         ██████████  99%               ║
║                                              ║
║  You will make a financially irresponsible  ║
║  decision that somehow changes your life    ║
║  for the better.                            ║
║                                              ║
║  Lucky number     69                        ║
║  Lucky month      September                 ║
║  Biggest threat   Your online shopping cart ║
╚══════════════════════════════════════════════╝
```

### Personality titles

- The Chaotic Millionaire
- The Accidental Influencer
- The Romantic Disaster
- The Professional Overthinker
- The Unexpected CEO
- The International Heartbreaker
- The Financial Miracle
- The Airport Regular
- The Main Character
- The Responsible Adult (Allegedly)
- The Retired Party Animal
- The Walking Plot Twist

### Predictions database

**Love**

- You will meet someone special while complaining about how difficult it is to meet someone special.
- Someone from your past will return. Change your Wi-Fi password.
- Your greatest romance will begin with a shared dislike of another person.

**Money**

- You will discover a new source of income and immediately spend it on flights.
- Your bank account will experience character development.
- One questionable investment will become your entire personality.

**Travel**

- You will book a spontaneous trip that becomes your favourite memory.
- You will visit a country you currently couldn't locate on a map.
- You will spend more time planning holidays than working.

**Life**

- You will finally start that hobby you bought all the equipment for.
- You will become surprisingly passionate about something incredibly boring.
- You will receive life-changing advice from someone who absolutely shouldn't be giving advice.

### Additional random attributes

- Lucky number.
- Lucky month.
- Lucky colour.
- Biggest threat.
- Unexpected talent.
- Most likely achievement.
- Personal motto for 2027.

I'd display a selection of these per result to avoid overcrowding.

### Visual direction

- Deep purple and midnight blue.
- Gold celestial illustrations.
- Stars, constellations and moons.
- Tarot card-inspired borders.
- Elegant serif typography.
- Glowing crystal ball.
- Animated percentage bars.
- A luxurious, slightly mysterious fortune-teller aesthetic.

### Technical requirements

- One photograph per session.
- Local JSON database of predictions.
- At least 100 predictions and 25 personality titles.
- Random scores for love, money, luck and drama.
- Predictions loosely correlated with their scores.
- Avoid repeating recent predictions across consecutive guests.
- Save the finished fortune card as a JPEG.

### Storage

```text
data/photos/predictions/
data/photos/predictions/cards/
```

| Difficulty | Party potential |
|---|---|
| Easy–medium | 9/10 |

---

## Proposed development split

| Developer | Responsibility |
|---|---|
| Codex | 🎬 GIF Booth and final integration |
| Other agent | 🚔 Busted! and 🔮 2027 Predictions |

GIF Booth requires deeper changes to the camera pipeline, recording lifecycle, state machine and background processing.

The other agent can develop Busted and Predictions together because they share a similar architecture. Both capture one photograph, select random content, and render a personalised result card with Pillow.

### Shared implementation agreement

| Mode | Internal ID | Python module |
|---|---|---|
| Busted! | `busted` | `busted.py` |
| GIF Booth | `gif-booth` | `gif_booth.py` |
| 2027 Predictions | `predictions` | `predictions.py` |

All mode media and mode-specific state use `data/photos/<mode-id>/` as their
root. Originals sit directly in that directory; generated output uses dedicated
subdirectories such as `collage/`, `records/`, `gifs/`, `thumbnails/`, and
`cards/`.

All three should:

- Run entirely offline.
- Support the existing Raspberry Pi camera and fake camera backend.
- Follow the existing mode architecture.
- Use the existing configurable countdown and automatic reset.
- Save results locally with unique filenames.
- Support touchscreen interaction.
- Include automated tests.
- Preserve the original photographs where applicable.
- Keep mode-specific assets, styles and logic in separate files where practical.

I'd also redesign the mode selection screen into a **3 × 2 grid** once all six experiences are ready, with a distinctive visual thumbnail for each mode.
