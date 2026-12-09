# LinkedIn post pack — QORVEX

---

## THE POST (main version)

**I built a bioinformatics platform. Then I tried to prove its AI was worthless.**

It worked.

QORVEX classifies DNA sequences as coding or non-coding.
Six models. 131 features. Homology-aware splits.

Every single one scored 1.000 on held-out data.

That is not a result. That is a red flag.

So I ran a test that needs no model at all.
Take the longest open reading frame. Divide by sequence length. Apply one threshold.

100% accuracy.
One line of arithmetic.

The "AI" had learned the annotation pipeline, not biology.
Ensembl constructs coding sequences as one uninterrupted ORF *by definition* — so of course ORF coverage separates the classes. The label was baked into the data.

So I went further.
I re-ran the stress test on held-out records only.

ROC-AUC fell from 0.890 to 0.845.
F1 from 0.808 to 0.786.

That 0.045 is exactly what memorisation was worth.

I only know that number because I went looking for the one that would embarrass me.

Then I changed the software so nobody could miss it:

→ the audit is a JSON artifact written at training time
→ it's served through the API next to the model metrics
→ it renders directly beneath the perfect scores in the UI
→ it's injected into every PDF report that cites the benchmark

You cannot get the flattering number without the explanation.

That's the part I think matters. A caveat in the documentation gets skipped under deadline pressure. A caveat built into the system doesn't.

The tool is open source, MIT licensed, 201 tests passing:
https://github.com/AdemolaTolulope/QORVEX

Curious how others handle this — is self-auditing standard practice in your lab, or the first thing to go when a deadline hits?

#bioinformatics #machinelearning #opensource #reproducibility #researchsoftware

---

## FIRST COMMENT (put this immediately after posting)

> The full audit, raw numbers and reproducibility record are in the repo under
> `backend/app/machine_learning/artifacts/`. If you want to run the circularity
> check on your own benchmark, it's ~20 lines: `scripts/audit_models.py`.

**Why a first comment:** LinkedIn suppresses reach on posts with external links
in the body. Put the link in the first comment and edit the post to say
"link in comments". 

---

## SHORTER VERSION (if you want punchier)

**My model scored 1.000 on held-out data.**
**So I tried to prove it was fake.**

It was.

One threshold on one derived statistic — longest ORF ÷ sequence length —
reproduces the label with 100% accuracy.

The classifier hadn't learned biology. It had learned how Ensembl builds
coding sequences.

Re-tested on held-out records only: ROC-AUC 0.890 → 0.845.

I shipped that finding as a feature of the tool instead of a footnote in the docs.

Open source: github.com/AdemolaTolulope/QORVEX

What's the most embarrassing result you've had to publish?

#bioinformatics #machinelearning #reproducibility

---

## IMAGE / CAROUSEL PLAN

**Option A — single image (safest)**

Use `docs/screenshots/07-machine-learning-full.png` — the tall one showing the
perfect 1.000 metrics AND the Evaluation Audit panel with the amber warning.

It tells the entire story in one frame: flawless numbers with the refutation
sitting directly underneath.

Crop the top 60% so the audit panel is visible without scrolling. Text is
unreadable on mobile if you post the full-height version.

**Option B — carousel (highest engagement if you'll do the work)**

6 slides, 1080×1350:

1. "My model scored 1.000. That was the problem." (big text, dark background)
2. The six-model table — all perfect scores
3. "One threshold. 100% accuracy. No model." + the ORF-coverage numbers
4. "So I re-tested on held-out data only: 0.890 → 0.845"
5. Screenshot of the Evaluation Audit panel in the UI
6. "The audit ships with the software." + repo link

Carousels get roughly 2× the dwell time of single images because people swipe.

**Do not** post the landing page screenshot as the main image. It's beautiful but
it looks like every other software promo. The ML audit panel is the differentiator.

---

## HONEST REACH EXPECTATIONS

**What actually happens:**
- Small/new accounts: 300–2,000 impressions, 20–80 reactions if it lands well
- A strong technical post with real comments can reach 5,000–15,000 impressions
- "Thousands of reactions" requires either a large existing following or a
  share from someone who has one

**What genuinely moves the needle, in order of impact:**

1. **Post Tue–Thu, 8–10am your audience's timezone.** Lagos morning hits European
   morning. US East Coast is 11am–1pm EAT.
2. **Reply to every comment in the first 2 hours.** Comment velocity is the
   single biggest algorithmic lever. A reply is worth more than a like.
3. **Ask 5–10 people to comment, not just like.** Liking does almost nothing.
4. **Tag nothing irrelevant.** No "follow for more" — it kills credibility with
   researchers specifically.
5. **Post the follow-up 4–6 days later.** "I posted about auditing my own model
   last week. Here's what three people told me I got wrong." Second posts
   outperform first posts because the audience already exists.
6. **Share it to relevant groups** (bioinformatics, computational biology,
   reproducible research) 24h after the main post, not immediately.

**What to avoid:**
- Emoji bullets (🧵🚀💡) — reads as marketing, researchers disengage
- "I'm thrilled to announce" — no
- Tagging 20 people
- Editable hashtag stuffing (max 5, all relevant)

---

## COMMENT REPLIES TO HAVE READY

**"Isn't 120 records too small?"**
> Yes, and I say so explicitly in the limitations. It's enough to demonstrate the
> circularity conclusively because the separation is absolute, not marginal — but
> it's far too small to characterise the distribution of human transcripts. The
> point isn't the model's quality, it's that the failure mode was detectable at
> any sample size.

**"This isn't new, circularity in ML benchmarks is well known."**
> Agreed, and that's part of my point — it's well known in the abstract and still
> routine in practice. The contribution isn't the observation, it's shipping the
> test as a software artifact rather than a paragraph in a limitations section.

**"Why not use Ribo-seq / proteomics data?"**
> That's exactly what a defensible benchmark would need — unannotated genomic
> windows with independent experimental evidence. I didn't have access to it. I
> flag that as the main limitation rather than pretending the fragment test
> solves it.

**"What does this mean for people using QORVEX?"**
> It's a reliable ORF-coverage discriminator for annotation-grade input. It is
> not a detector of coding potential in unannotated sequence, and no accuracy
> figure in the repo transfers there.

---

## BEFORE YOU POST — 15-MINUTE CHECKLIST

- [ ] Add the screenshot gallery to the repo (already done — verified live)
- [ ] Pin the repo on your GitHub profile
- [ ] Make sure the README renders on mobile (GitHub mobile is ~400px)
- [ ] **Strongly consider** archiving to Zenodo first — get a DOI badge in the
      README. Researchers trust a DOI more than a bare GitHub link, and it takes
      ~10 minutes.
- [ ] Check the repo has Topics set: `bioinformatics`, `machine-learning`,
      `python`, `genomics`, `open-reading-frames` — this drives GitHub discovery
- [ ] Read the post out loud once. If a sentence feels like marketing, cut it.

---

## WHY THIS POST CAN WORK

The hook is a **negative result about your own work**, which is rare enough to be
interesting and credible enough that researchers will read past line two.

Most software announcements say "look what I built." This one says "look what I
got wrong, and here's the receipt." That's a different category of post, and it's
the one technical audiences actually respond to.

The risk: someone will say "so your tool doesn't work?" — which is exactly why
the reply above is prepared. Answer it head-on: the tool works for what it's
validated on, and the audit *is* the contribution.
