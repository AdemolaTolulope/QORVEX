# LinkedIn post — plain-language version (comment-for-link)

---

## THE POST

I taught an AI to spot genes in DNA.

It scored perfectly. 100%.

That was the moment I knew something was wrong.

Here's the thing nobody tells you about DNA.

It's written in four letters — A, C, G, T — with no spaces and no punctuation. One continuous string. A single human gene can run 10,000 letters long.

Somewhere in that wall of letters, cells find "recipes" for proteins. A recipe starts at a START mark, runs in three-letter words (each word is one amino acid), and ends at a STOP mark.

That stretch has a name: an open reading frame.

Finding one is a solved problem. Knowing which ones actually mean something is not.

So I built QORVEX to find them, then put machine learning on top: give it a DNA sequence, it tells you "protein recipe" or "not a protein recipe."

Six different AI models. 131 measurements per sequence.

Every one scored 1.000. Perfect.

And that is exactly what a broken experiment looks like.

So I ran a test that uses no AI at all.

Take the longest reading frame. Divide it by the total length. Apply one threshold.

100% accuracy.

No learning. One line of arithmetic.

Here's why it worked.

The scientists who built my training data labelled a sequence "protein recipe" if it contained one long unbroken reading frame. That is the definition — that's literally how the database constructs these records.

Then I handed my AI a measurement: "how much of this sequence is one long unbroken reading frame?"

I gave it the answer key, then acted surprised when it got everything right.

The numbers were brutal.

Sequences labelled as protein recipes: at least 96.7% of their length sat inside one unbroken reading frame.

Sequences labelled as non-coding: never more than 75.5%.

Zero overlap. One threshold separates them completely.

My AI hadn't learned biology. It had learned how the database was built.

So I went looking for how much worse it really was.

I tested again on data it had genuinely never seen — on a scale where 0.5 is guessing and 1.0 is perfect, it fell from 0.89 to 0.85.

That's the honest number. I only have it because I went hunting for the number that would embarrass me.

Then I changed the software so nobody could miss it.

The audit is written the moment the model trains. It's served through the API. It sits directly under the perfect scores in the interface. It gets injected into every report the tool generates.

You cannot reach the flattering number without the explanation sitting next to it.

A warning in the documentation gets skipped at 2am before a deadline. A warning built into the system does not.

Why am I telling you this?

Because this failure is everywhere. Any time someone trains a model to detect something, and the data was labelled using the same signal the model is fed, you get a perfect score that measures nothing at all.

Checking for it takes an afternoon. Almost nobody does.

The tool is open source, MIT licensed, 201 tests passing.

Comment "AUDIT" below and I'll send you the code and a breakdown of what's inside it.

Tell me something too — what's the most embarrassing result you've had to publish?

#bioinformatics #machinelearning #opensource #reproducibility #datascience

---

## ⚠️ THE COMMENT-FOR-LINK PROBLEM (read before posting)

**LinkedIn will not let you message a stranger.** You can only DM 1st-degree
connections, or people with Open Profile enabled (Premium). If 200 people
comment "AUDIT" and most are not connections, your DM attempt silently fails
and you look unresponsive.

**Three fixes, best first:**

**Option 1 — public reply (works 100%, zero friction)**
Replace the CTA with:
> "Comment AUDIT and I'll reply to your comment with the link."

Reply publicly to every comment with the repo link. Slower, but it never fails,
it boosts comment count (LinkedIn rewards this), and everyone else watching
learns the link too. **Use this one.**

**Option 2 — profile link**
> "It's pinned to my profile — comment AUDIT if you want me to walk you through it."

Put the repo in your LinkedIn profile's Featured section. Then "send the link"
becomes "here's my profile."

**Option 3 — connection gate**
> "Comment AUDIT and send a connection request — I'll send it across."

Works but adds a step. Expect ~30% drop-off.

**Do not** promise a DM you cannot deliver to non-connections.

---

## WHAT TO ACTUALLY SEND BACK (the reply/DM template)

**Public comment reply (short):**

> Here you go → github.com/AdemolaTolulope/QORVEX
>
> Start with `backend/app/machine_learning/artifacts/evaluation_audit.json` — that's
> the audit file. The circularity test itself is ~20 lines in
> `scripts/audit_models.py` if you want to run it on your own benchmark.

**DM for connections (longer — this is where you explain what's inside):**

> Thanks for asking — here's the breakdown.
>
> **The repo:** github.com/AdemolaTolulope/QORVEX
>
> **If you only look at one thing:**
> `backend/app/machine_learning/artifacts/evaluation_audit.json`
> It contains the result of asking "can a single threshold beat the model?" —
> plus the held-out re-test showing 0.890 → 0.845.
>
> **If you want to run the circularity check on your own model:**
> `scripts/audit_models.py` — about 20 lines. You need your labels and one
> derived statistic. It tells you whether your benchmark is measuring the label.
>
> **The software itself:** ten analysis modules (sequence composition,
> six-frame translation, ORF discovery, protein characterisation, variant
> annotation, ML classification, benchmarking, 3D viewer, PDF reporting,
> data export). Python + React, MIT licensed, 201 tests passing.
>
> **Honest limits** — all in the README: 120 records, human only, negatives are
> annotated non-coding transcripts not random intergenic sequence. It's a
> reliable ORF-coverage discriminator for annotation-grade input. It is not a
> coding-potential detector for unannotated sequence.
>
> Happy to answer anything specific about the audit method.

---

## WHY THIS VERSION WORKS FOR A NON-SPECIALIST

Every technical term is defined the first time it appears:

| Term | How it's handled in the post |
|---|---|
| DNA / nucleotides | "four letters — A, C, G, T — with no spaces" |
| Gene | "recipes for proteins" |
| Codon | "three-letter words (each word is one amino acid)" |
| Open reading frame | "starts at a START mark, runs in three-letter words, ends at a STOP mark" |
| Coding vs non-coding | "protein recipe" vs "not a protein recipe" |
| Held-out data | "data it had genuinely never seen" |
| ROC-AUC 0.890/0.845 | "on a scale where 0.5 is guessing and 1.0 is perfect, it fell from 0.89 to 0.85" |
| Circularity | "I gave it the answer key, then acted surprised when it got everything right" |
| SHAP / features | "131 measurements per sequence" (never named — not needed) |

**The analogy carrying the whole post:** the AI was handed the answer key and
marked correct. That's what a reader will repeat to someone else tomorrow. That
is what makes a post spread.

---

## SHORTER VERSION (if the long one underperforms)

Same story, half the length. Post this 5–7 days later if the first does well.

> I taught an AI to spot genes in DNA. It scored 100%. Perfect.
>
> That's what a broken experiment looks like.
>
> DNA is four letters with no spaces. Cells find "recipes" in there — stretches
> that start at a START mark and run in three-letter words until a STOP.
>
> Scientists labelled my training data "recipe" if it contained one long unbroken
> stretch like that.
>
> Then I gave the AI a measurement: "how much of this is one long unbroken stretch?"
>
> I handed it the answer key.
>
> So I tested it with no AI at all — one arithmetic rule, one threshold. 100% accurate.
>
> When I re-tested on data it had truly never seen, it dropped from 0.89 to 0.85.
>
> That's the real number. I only found it because I went looking for the number that would embarrass me.
>
> So I built the audit into the software — it renders under the perfect scores, so you can't get the good number without the explanation.
>
> Repo in the comments. What's the most embarrassing result you've had to publish?
>
> #bioinformatics #machinelearning #reproducibility

---

## POSTING MECHANICS

**Timing:** Tue–Thu, 8–10am West Africa Time. That's European morning and catches
US East Coast at 3–5am (they see it when they wake).

**First 2 hours decide everything.** Reply to every comment. A reply is worth
more to the algorithm than a like, and it keeps the post "active."

**Ask 5–10 people to comment** — not like. Comments count, likes barely do.

**Image:** use a crop of `docs/screenshots/07-machine-learning-full.png` showing
the perfect 1.000 metrics AND the amber Evaluation Audit warning underneath.
That single frame is the whole story. Text is unreadable on mobile if you post
the full height — crop to the top 55%.

**Do not** use the landing page as the image. It looks like every other software
promo. The audit panel is the thing nobody else has.

**Hashtags:** keep all five. No "follow me for more."
