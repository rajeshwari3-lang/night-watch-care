# Design: who the user really is

The patient may be elderly or unable to read. The family member or attendant is the real operator. The design follows from that.

## Study idea -> Care companion version

| Study idea | Care companion version |
|---|---|
| Explain simply | Medicine explained by voice in the patient's language (Amazon Polly, Amazon Translate) |
| Visualize with a video | Short animated explainer: "what this drip does" |
| Quizzes and games | Voice teach-back for the patient. Streaks and a short check for caregivers only |
| Group study | Family circle: relatives share one patient view and get the same alerts |
| Career and competition guidance | Does not fit. Parked for a later hackathon |

## Patient side: voice-first, no tests

A quiz would feel like an exam to an elderly or less-educated patient, so it is dropped. The goal behind it, checking they understood, is kept.

- **Teach-back by voice.** After the explanation the app asks, "Which one is the morning tablet?" The patient taps one of two big pictures or speaks the answer. No score and no "wrong" screen.
- **Two big buttons.** "I took it" and "Call nurse". Large text, high contrast.
- **Pictures of the tablet** (colour and shape) so they can match it to what they hold.
- **Their language**, spoken slowly, with a repeat button (Polly and Translate).
- **Gentle reminders** at the right time, repeated if ignored, with an automatic message to the family after a missed dose.

## Escalation

If the patient is confused or does not answer, the app alerts the relative or nurse.

## Caregiver and family view

This is where quiz-like features stay:

- Streaks for doses taken on time.
- A short "do you know what to watch for?" check for the caregiver.
- One shared patient view and the same alerts for every relative in the family circle.

## Note for the demo video

Say that the quiz-style game applies to caregivers and the family circle, and that the patient gets a simple voice-first flow. This shows the design considered who the user really is, which supports the design and usability criterion.
