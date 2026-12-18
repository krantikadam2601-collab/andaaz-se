import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  ChefHat,
  Eye,
  GraduationCap,
  Hand,
  MessageSquareQuote,
  Mic,
  PlaySquare,
  Sparkles,
  Wrench,
} from 'lucide-react';
import {
  FrameIllustration,
  HeroEditorialArt,
  ProcessIcon,
} from '../components/illustrations/Illustrations';
import { MOCK_SEGMENTS } from '../data/mockTranscript';
import { formatRange } from '../utils/formatTimestamp';

const PROCESS_STEPS: Array<{
  step: 1 | 2 | 3 | 4 | 5;
  title: string;
  text: string;
  offset?: boolean;
}> = [
  {
    step: 1,
    title: 'Upload a video',
    text: 'Start with a real-world clip where speech and physical action unfold together.',
  },
  {
    step: 2,
    title: 'Extract timestamped speech',
    text: 'Capture exact spoken words and segment timings without rewriting a syllable.',
    offset: true,
  },
  {
    step: 3,
    title: 'Understand visual actions',
    text: 'Observe gestures, hands, utensils, and objects directly visible in sampled frames.',
  },
  {
    step: 4,
    title: 'Align speech & evidence',
    text: 'Link ambiguous phrases to the exact moments where actions clarify intent.',
    offset: true,
  },
  {
    step: 5,
    title: 'Generate interpretation',
    text: 'Present enriched meaning separately, surfacing uncertainty when evidence is weak.',
  },
];

const APPLICATIONS = [
  {
    title: 'Cooking instructions',
    status: 'Current demo',
    active: true,
    icon: ChefHat,
    desc: 'Clarify everyday shorthand like “a little more” or “turn it down right here” using visible ingredients and tools.',
  },
  {
    title: 'Education',
    status: 'Future domain',
    active: false,
    icon: GraduationCap,
    desc: 'Keep spoken explanations tied to board diagrams, lab demonstrations, and worked steps.',
  },
  {
    title: 'Accessibility',
    status: 'Future domain',
    active: false,
    icon: Eye,
    desc: 'Offer richer multimodal context where audio-only captions leave references ambiguous.',
  },
  {
    title: 'Workplace demos',
    status: 'Future domain',
    active: false,
    icon: Wrench,
    desc: 'Preserve exact procedural cues when technicians point at valves, settings, or assemblies.',
  },
  {
    title: 'Tutorials',
    status: 'Future domain',
    active: false,
    icon: PlaySquare,
    desc: 'Connect creator narration to on-screen edits, tool selections, and material changes.',
  },
  {
    title: 'Human-computer interaction',
    status: 'Future domain',
    active: false,
    icon: Hand,
    desc: 'Ground conversational prompts in shared visual attention and physical gestures.',
  },
];

export const LandingPage: React.FC = () => {
  const [activeIdx, setActiveIdx] = useState(1);
  const demoSegments = MOCK_SEGMENTS.slice(0, 4);
  const activeSegment = demoSegments[activeIdx] ?? demoSegments[0];

  return (
    <>
      {/* HERO */}
      <section className="hero">
        <div className="container hero__grid">
          <div className="animate-enter">
            <span className="eyebrow">
              <Sparkles size={14} aria-hidden="true" />
              Multimodal Context Alignment
            </span>
            <h1 className="hero__title">
              Some things are said. Some things are shown. We <em>preserve both.</em>
            </h1>
            <p className="hero__lead">
              Andaaz Se connects spoken language with visual evidence—actions, gestures, and
              objects—to understand meaning beyond words, while keeping the original transcript
              untouched.
            </p>
            <div className="hero__actions">
              <Link to="/studio" className="btn btn--primary btn--lg">
                Explore the experience
                <ArrowRight size={18} aria-hidden="true" />
              </Link>
              <a href="#how-it-works" className="btn btn--secondary btn--lg">
                How it works
              </a>
            </div>
            <div className="hero__meta">
              <span className="hero__meta-item">
                <Mic size={15} color="#BA5836" aria-hidden="true" />
                Verbatim speech preserved
              </span>
              <span className="hero__meta-item">
                <Eye size={15} color="#4B5C3E" aria-hidden="true" />
                Visual evidence grounded
              </span>
              <span className="hero__meta-item">
                <BookOpen size={15} color="#963F22" aria-hidden="true" />
                Uncertainty shown honestly
              </span>
            </div>
          </div>

          <div className="hero__art-wrap animate-enter-delay-1">
            <div className="hero__art-frame">
              <HeroEditorialArt />
            </div>
            <p
              className="editorial-note"
              style={{ marginTop: '0.7rem', textAlign: 'right' }}
            >
              Plate 01 — Aligning spoken cue (12.0s) with observed action (12.5s)
            </p>
          </div>
        </div>
      </section>

      {/* PROBLEM & SIDE-BY-SIDE COMPARISON (Dark Chocolate Contrast Band) */}
      <section className="comparison-band" aria-labelledby="comparison-title">
        <div className="container">
          <div className="comparison-band__header">
            <p className="eyebrow eyebrow--light">Why transcription falls short</p>
            <h2 id="comparison-title" className="comparison-band__title">
              Ordinary transcripts capture the words. The camera holds the reference.
            </h2>
            <p className="comparison-band__lead">
              In real demonstrations, people speak naturally with pronouns and shorthand. Andaaz Se
              never overwrites what was said—it layers observed visual context right beside it.
            </p>
          </div>

          <div className="comparison-grid">
            <article className="compare-card compare-card--speech">
              <div>
                <span className="modality-tag modality-tag--speech">Speech Only</span>
              </div>
              <p className="compare-card__quote compare-card__quote--dim">
                “Add a little more.”
              </p>
              <p style={{ color: 'var(--text-inverse-muted)', fontSize: '0.92rem' }}>
                Add a little more of <em>what</em>? Into <em>which</em> vessel? Without visual
                context, the instruction loses the very object that makes it usable.
              </p>
              <div style={{ marginTop: 'auto', fontSize: '0.8rem', color: 'var(--saffron-soft)' }} className="mono-time">
                00:12.0 – 00:15.0 · Original audio transcript
              </div>
            </article>

            <div className="compare-arrow" aria-hidden="true">
              <ArrowRight size={24} />
              <span className="sr-only">aligned with visual evidence becomes</span>
            </div>

            <article className="compare-card compare-card--aligned">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <span className="modality-tag modality-tag--inferred">Speech + Visual Context</span>
                <span className="mono-time" style={{ color: 'var(--umber)' }}>frame_001 · 00:12.5</span>
              </div>
              <p className="compare-card__quote compare-card__quote--rich">
                “Add a little more <mark>sugar</mark> to the <mark>mixture</mark>.”
              </p>
              <dl className="compare-card__evidence">
                <div className="compare-card__row">
                  <dt>Original speech</dt>
                  <dd>“Add a little more”</dd>
                </div>
                <div className="compare-card__row">
                  <dt>Detected action</dt>
                  <dd>Person adds sugar to a bowl</dd>
                </div>
                <div className="compare-card__row">
                  <dt>Referenced object</dt>
                  <dd>Sugar</dd>
                </div>
              </dl>
            </article>
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section id="how-it-works" className="section section--sage">
        <div className="container">
          <div className="section__header">
            <div>
              <p className="eyebrow eyebrow--olive">Cross-Modal Pipeline</p>
              <h2 className="section__title">How Andaaz Se connects both worlds</h2>
            </div>
            <p className="section__desc">
              Every stage keeps observation distinct from inference, so you can trace each enriched
              note straight back to the spoken words and sampled frame.
            </p>
          </div>

          <div className="process-grid">
            {PROCESS_STEPS.map((item) => (
              <article
                key={item.step}
                className={`process-step ${item.offset ? 'process-step--offset' : ''}`}
              >
                <span className="process-step__num">0{item.step}</span>
                <ProcessIcon step={item.step} className="process-step__icon" />
                <h3 className="process-step__title">{item.title}</h3>
                <p className="process-step__text">{item.text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* INTERACTIVE SAMPLE DEMO */}
      <section className="section" aria-labelledby="interactive-demo-heading">
        <div className="container">
          <div className="section__header">
            <div>
              <p className="eyebrow">
                <MessageSquareQuote size={14} aria-hidden="true" />
                Interactive Sample · Mock Data
              </p>
              <h2 id="interactive-demo-heading" className="section__title">
                Select a spoken line to reveal its visual context
              </h2>
            </div>
            <Link to="/studio" className="btn btn--dark btn--md">
              Open full Context Studio
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>

          <div className="mini-demo">
            <div className="mini-demo__list" role="listbox" aria-label="Sample transcript segments">
              {demoSegments.map((seg, idx) => (
                <button
                  key={`${seg.timestamp_start}-${seg.timestamp_end}`}
                  type="button"
                  role="option"
                  aria-selected={idx === activeIdx}
                  onClick={() => setActiveIdx(idx)}
                  className={`mini-demo__item ${idx === activeIdx ? 'mini-demo__item--active' : ''}`}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
                    <span className="mono-time" style={{ color: 'var(--umber)' }}>
                      {formatRange(seg.timestamp_start, seg.timestamp_end)}
                    </span>
                    {seg.uncertainty ? (
                      <span className="modality-tag modality-tag--uncertain">Uncertain</span>
                    ) : (
                      <span className="modality-tag modality-tag--visual">Aligned</span>
                    )}
                  </div>
                  <span className="mini-demo__speech">“{seg.original_speech}”</span>
                </button>
              ))}
            </div>

            <div className="mini-demo__output">
              <div className="mini-demo__scene">
                <FrameIllustration
                  frameRef={activeSegment.visual_evidence?.frame_reference ?? null}
                  caption={activeSegment.detected_action ?? 'Visual scene'}
                />
              </div>

              <div className="mini-demo__layers">
                <div className="mini-demo__layer mini-demo__layer--speech">
                  <div className="mini-demo__layer-label">1. Actually Spoken (Unchanged)</div>
                  <p style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem' }}>
                    “{activeSegment.original_speech}”
                  </p>
                </div>

                <div className="mini-demo__layer mini-demo__layer--visual">
                  <div className="mini-demo__layer-label">2. Directly Observed</div>
                  <p style={{ fontSize: '0.92rem' }}>
                    {activeSegment.detected_action ?? 'No visual action detected.'}
                    {activeSegment.referenced_object ? (
                      <>
                        {' '}
                        <strong style={{ color: 'var(--olive-deep)' }}>
                          · Object: {activeSegment.referenced_object}
                        </strong>
                      </>
                    ) : (
                      <> · Object: Not confirmed</>
                    )}
                  </p>
                </div>

                <div
                  className={`mini-demo__layer ${
                    activeSegment.uncertainty ? 'mini-demo__layer--uncertain' : 'mini-demo__layer--inferred'
                  }`}
                >
                  <div className="mini-demo__layer-label">
                    3. Inferred Using Both Modalities
                  </div>
                  <p style={{ fontSize: '0.94rem', fontWeight: 500 }}>
                    {activeSegment.enriched_interpretation ??
                      'No enriched interpretation available without visual evidence.'}
                  </p>
                  {activeSegment.uncertainty && (
                    <p style={{ marginTop: '0.35rem', fontSize: '0.82rem', color: '#6B460D' }}>
                      Uncertainty: {activeSegment.uncertainty}
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* APPLICATIONS */}
      <section className="section section--parchment" aria-labelledby="applications-heading">
        <div className="container">
          <div className="section__header">
            <div>
              <p className="eyebrow">Domain-Independent Architecture</p>
              <h2 id="applications-heading" className="section__title">
                Starting in the kitchen. Designed for real-world demos.
              </h2>
            </div>
            <p className="section__desc">
              Cooking is our first demonstration domain because unspoken cues happen constantly.
              The same alignment contract can extend to other domains in future work.
            </p>
          </div>

          <div className="apps-grid">
            {APPLICATIONS.map((app) => {
              const Icon = app.icon;
              return (
                <article
                  key={app.title}
                  className={`app-card ${app.active ? 'app-card--active' : ''}`}
                >
                  <div className="app-card__top">
                    <Icon
                      size={22}
                      color={app.active ? '#4B5C3E' : '#6A5244'}
                      aria-hidden="true"
                    />
                    <span
                      className={`modality-tag ${
                        app.active ? 'modality-tag--visual' : 'modality-tag--mock'
                      }`}
                    >
                      {app.status}
                    </span>
                  </div>
                  <h3 className="app-card__title">{app.title}</h3>
                  <p className="app-card__desc">{app.desc}</p>
                </article>
              );
            })}
          </div>
        </div>
      </section>
    </>
  );
};
