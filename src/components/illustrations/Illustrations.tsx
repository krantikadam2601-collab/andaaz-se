import React from 'react';

/**
 * Original Adobe Illustrator-inspired editorial SVG artwork for Andaaz Se.
 * Hand-drawn ink strokes, cut-paper shapes, warm kitchen motifs, halftone accents.
 * No emojis, no external images, no generic robot/AI brain tropes.
 */

export const BrandMark: React.FC<{ className?: string }> = ({ className }) => (
  <svg
    className={className}
    viewBox="0 0 64 64"
    fill="none"
    aria-hidden="true"
  >
    <rect width="64" height="64" rx="14" fill="#231610" />
    <circle cx="49" cy="15" r="4" fill="#C98D2B" opacity="0.85" />
    {/* Speech bubble overlapping a kitchen bowl rim */}
    <path
      d="M12 31c0-8.6 7.8-15.6 17.5-15.6 4.6 0 8.8 1.6 12 4.2l8-2.2-3.4 7.1c.8 2.1 1.2 4.3 1.2 6.5 0 8.6-7.8 15.6-17.5 15.6H16l5.1-4.5C15.5 39.8 12 35.7 12 31Z"
      fill="#F7F2E8"
      stroke="#BA5836"
      strokeWidth="2.4"
      strokeLinejoin="round"
    />
    {/* Visual observation lens / spoon curve */}
    <path
      d="M21 34c4.2-6.5 15.4-6.5 19.6 0"
      stroke="#4B5C3E"
      strokeWidth="2.8"
      strokeLinecap="round"
    />
    <circle cx="30.8" cy="26.5" r="3.4" fill="#C98D2B" stroke="#231610" strokeWidth="1.2" />
    <circle cx="24" cy="40.5" r="1.4" fill="#BA5836" />
    <circle cx="29" cy="42" r="1.2" fill="#4B5C3E" />
  </svg>
);

export const HeroEditorialArt: React.FC = () => (
  <svg
    viewBox="0 0 640 540"
    fill="none"
    role="img"
    aria-label="Editorial illustration showing spoken words connected to a hand pouring sugar into a stoneware bowl along a multimodal timeline"
    style={{ width: '100%', height: 'auto' }}
  >
    <defs>
      <pattern id="halftone-olive" x="0" y="0" width="12" height="12" patternUnits="userSpaceOnUse">
        <circle cx="3" cy="3" r="1.6" fill="#4B5C3E" opacity="0.22" />
        <circle cx="9" cy="9" r="1.2" fill="#4B5C3E" opacity="0.14" />
      </pattern>
      <pattern id="halftone-rust" x="0" y="0" width="10" height="10" patternUnits="userSpaceOnUse">
        <circle cx="3" cy="3" r="1.4" fill="#BA5836" opacity="0.18" />
      </pattern>
      <filter id="paper-shadow" x="-10%" y="-10%" width="125%" height="125%">
        <feDropShadow dx="4" dy="6" stdDeviation="4" floodColor="#231610" floodOpacity="0.14" />
      </filter>
    </defs>

    {/* Layered cut-paper background shapes */}
    <rect x="14" y="14" width="612" height="512" rx="22" fill="#F7F2E8" stroke="#231610" strokeWidth="2.2" />
    <path
      d="M44 128C48 64 148 34 248 50c74 12 108 58 176 54 66-4 144-42 178 24 22 44 12 142-22 192-48 70-130 58-226 68-98 10-226 62-286-18-38-50-30-164-24-242Z"
      fill="#DFE4D4"
    />
    <path
      d="M358 310c46-54 176-66 232-10 38 38 30 144-16 184-62 54-198 46-246-12-34-42-8-118 30-162Z"
      fill="url(#halftone-rust)"
    />
    <circle cx="524" cy="112" r="56" fill="#F0DFB7" stroke="#231610" strokeWidth="1.6" strokeDasharray="5 5" />
    <circle cx="118" cy="402" r="64" fill="url(#halftone-olive)" />

    {/* Illustrated table ledge */}
    <path
      d="M36 418c130-16 420-16 568 0v88H36v-88Z"
      fill="#231610"
      opacity="0.96"
    />
    <path d="M36 418c140-12 418-12 568 0" stroke="#C98D2B" strokeWidth="3" />

    {/* Timeline rail on table edge connecting both modalities */}
    <line x1="78" y1="454" x2="562" y2="454" stroke="#F7F2E8" strokeWidth="2.2" strokeLinecap="round" opacity="0.7" />
    <circle cx="152" cy="454" r="7" fill="#BA5836" stroke="#F7F2E8" strokeWidth="2" />
    <rect x="313" y="447" width="14" height="14" transform="rotate(45 320 454)" fill="#738364" stroke="#F7F2E8" strokeWidth="2" />
    <circle cx="484" cy="454" r="7" fill="#C98D2B" stroke="#F7F2E8" strokeWidth="2" />
    <text x="152" y="482" textAnchor="middle" fill="#F0DFB7" fontFamily="DM Sans, sans-serif" fontSize="11" fontWeight="700" letterSpacing="1.2">00:12.0 SPEECH</text>
    <text x="320" y="482" textAnchor="middle" fill="#DFE4D4" fontFamily="DM Sans, sans-serif" fontSize="11" fontWeight="700" letterSpacing="1.2">00:12.5 ACTION</text>
    <text x="484" y="482" textAnchor="middle" fill="#F7F2E8" fontFamily="DM Sans, sans-serif" fontSize="11" fontWeight="700" letterSpacing="1.2">00:15.0 MEANING</text>

    {/* Botanical rosemary / sage sprig accent */}
    <g stroke="#37452C" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M98 378c10-40 24-76 48-112" />
      <path d="M112 344c-14-4-24-12-26-22 12 2 22 8 26 22Z" fill="#738364" />
      <path d="M120 318c14-2 26-8 32-18-12-2-24 2-32 18Z" fill="#4B5C3E" />
      <path d="M132 292c-12-6-20-16-20-26 10 4 18 12 20 26Z" fill="#738364" />
      <path d="M138 278c12 0 22-4 28-12-10-4-20-2-28 12Z" fill="#738364" />
    </g>

    {/* Cut-paper Speech Bubble Card (Left-top modality: Words) */}
    <g filter="url(#paper-shadow)" className="animate-float" style={{ transformOrigin: '180px 140px' }}>
      <path
        d="M66 90c0-13.2 10.8-24 24-24h196c13.2 0 24 10.8 24 24v78c0 13.2-10.8 24-24 24H156l-34 32 6-32H90c-13.2 0-24-10.8-24-24V90Z"
        fill="#FCF9F3"
        stroke="#231610"
        strokeWidth="2.6"
        strokeLinejoin="round"
      />
      <rect x="84" y="84" width="110" height="22" rx="11" fill="#F6E6DE" stroke="#BA5836" strokeWidth="1.2" />
      <text x="139" y="99" textAnchor="middle" fill="#963F22" fontFamily="DM Sans, sans-serif" fontSize="10" fontWeight="700" letterSpacing="1.2">ORIGINAL SPEECH</text>
      <text x="86" y="140" fill="#231610" fontFamily="Fraunces, Georgia, serif" fontSize="24" fontStyle="italic" fontWeight="500">“Add a little</text>
      <text x="86" y="169" fill="#231610" fontFamily="Fraunces, Georgia, serif" fontSize="24" fontStyle="italic" fontWeight="500">more.”</text>
      {/* Tiny ink waveform */}
      <path d="M236 154v-14M245 162v-30M254 150v-6M263 166v-38M272 156v-18M281 151v-8M290 158v-22" stroke="#BA5836" strokeWidth="2.6" strokeLinecap="round" />
    </g>

    {/* Connecting hand-drawn curved ink arrow from speech to action */}
    <path
      d="M312 146c54 8 84 36 86 78"
      stroke="#BA5836"
      strokeWidth="2.8"
      strokeDasharray="6 6"
      strokeLinecap="round"
      fill="none"
    />
    <path d="M391 214l7 13 9-12" stroke="#BA5836" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" fill="none" />

    {/* Illustrated Hand tilting a ceramic spoon/jar pouring sugar */}
    <g filter="url(#paper-shadow)">
      {/* Forearm / sleeve in olive linen */}
      <path
        d="M584 140l-92 48c-12 6-26 2-32-10-4-8-2-18 4-24l86-56 34 42Z"
        fill="#4B5C3E"
        stroke="#231610"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
      <path d="M462 156l32 42" stroke="#F7F2E8" strokeWidth="2" strokeDasharray="3 4" opacity="0.65" />
      {/* Hand with expressive ink lines */}
      <path
        d="M468 158c-18-8-38-4-50 8-12 12-12 24-4 30 6 4 14 2 22-4 2 8 10 12 20 8 8-3 18-10 24-18l-12-24Z"
        fill="#D8A07E"
        stroke="#231610"
        strokeWidth="2.4"
        strokeLinejoin="round"
      />
      <path d="M430 176c6-4 12-4 18-2" stroke="#231610" strokeWidth="1.6" strokeLinecap="round" />
      <path d="M436 186c5-2 10-2 16 0" stroke="#231610" strokeWidth="1.6" strokeLinecap="round" />

      {/* Sugar scoop / tilted wooden spoon */}
      <path
        d="M424 184c-12-6-34-12-46-2-8 7-8 18 2 24 12 7 34 2 44-8"
        fill="#F0DFB7"
        stroke="#231610"
        strokeWidth="2.4"
        strokeLinejoin="round"
      />
      {/* Sugar mound on spoon */}
      <path d="M376 186c8-12 24-14 34-4" fill="#FCF9F3" stroke="#231610" strokeWidth="1.8" />
    </g>

    {/* Falling sugar crystals */}
    <g fill="#FCF9F3" stroke="#231610" strokeWidth="1.2">
      <circle cx="372" cy="216" r="3" />
      <circle cx="364" cy="232" r="2.2" />
      <circle cx="378" cy="242" r="2.8" />
      <rect x="366" y="256" width="5" height="5" transform="rotate(24 366 256)" />
      <circle cx="356" cy="272" r="2.4" />
      <circle cx="374" cy="278" r="2.6" />
      <circle cx="363" cy="292" r="2.2" />
      <circle cx="348" cy="252" r="2" fill="#F0DFB7" />
      <circle cx="382" cy="264" r="2.2" fill="#F0DFB7" />
    </g>

    {/* Small ceramic spice jar on ledge */}
    <g transform="translate(158 312)">
      <rect x="12" y="14" width="60" height="92" rx="14" fill="#D6ADA0" stroke="#231610" strokeWidth="2.4" />
      <rect x="20" y="0" width="44" height="16" rx="4" fill="#C98D2B" stroke="#231610" strokeWidth="2.2" />
      <rect x="20" y="42" width="44" height="38" rx="4" fill="#FCF9F3" stroke="#231610" strokeWidth="1.6" />
      <text x="42" y="65" textAnchor="middle" fill="#231610" fontFamily="Fraunces, serif" fontSize="11" fontWeight="600">SUGAR</text>
      <path d="M24 92c12 4 24 4 36 0" stroke="#963F22" strokeWidth="1.8" strokeLinecap="round" opacity="0.5" />
    </g>

    {/* Main terracotta stoneware bowl */}
    <g filter="url(#paper-shadow)">
      {/* Steam / aroma lines */}
      <path d="M312 276c-6-12 6-22 0-34" stroke="#6A5244" strokeWidth="2" strokeLinecap="round" opacity="0.55" />
      <path d="M336 270c-5-14 7-24 2-36" stroke="#6A5244" strokeWidth="2" strokeLinecap="round" opacity="0.45" />
      {/* Mixture ellipse */}
      <ellipse cx="352" cy="316" rx="108" ry="22" fill="#F0DFB7" stroke="#231610" strokeWidth="2.4" />
      <path d="M276 316c24 8 46-6 78 2 24 6 44-4 68-2" stroke="#C98D2B" strokeWidth="2" strokeLinecap="round" opacity="0.7" />
      {/* Bowl body */}
      <path
        d="M242 316c2 58 46 102 110 102s108-44 110-102c-36 16-74 22-110 22s-74-6-110-22Z"
        fill="#BA5836"
        stroke="#231610"
        strokeWidth="2.8"
        strokeLinejoin="round"
      />
      {/* Ceramic decorative stripe */}
      <path
        d="M254 348c32 14 66 20 98 20s66-6 98-20"
        stroke="#F7F2E8"
        strokeWidth="4.5"
        strokeLinecap="round"
        opacity="0.88"
      />
      <path
        d="M272 374c26 10 54 15 80 15s54-5 80-15"
        stroke="#231610"
        strokeWidth="2"
        strokeDasharray="6 7"
        strokeLinecap="round"
        opacity="0.6"
      />
      {/* Foot ring */}
      <path d="M306 414h92l-6 10h-80l-6-10Z" fill="#963F22" stroke="#231610" strokeWidth="2.2" strokeLinejoin="round" />
    </g>

    {/* Editorial callout tag — Enriched interpretation */}
    <g transform="translate(416 254)" filter="url(#paper-shadow)">
      <rect x="0" y="0" width="174" height="68" rx="10" fill="#FCF9F3" stroke="#231610" strokeWidth="2" />
      <rect x="10" y="9" width="88" height="16" rx="8" fill="#E5EADC" />
      <text x="54" y="21" textAnchor="middle" fill="#37452C" fontFamily="DM Sans, sans-serif" fontSize="9" fontWeight="700" letterSpacing="0.8">DETECTED</text>
      <text x="12" y="42" fill="#231610" fontFamily="Fraunces, serif" fontSize="13.5" fontWeight="600">Action: Adding sugar</text>
      <text x="12" y="58" fill="#6A5244" fontFamily="DM Sans, sans-serif" fontSize="11">Object: Sugar · Bowl</text>
    </g>
    <line x1="416" y1="286" x2="386" y2="274" stroke="#231610" strokeWidth="1.6" strokeDasharray="3 3" />
    <circle cx="386" cy="274" r="3.5" fill="#4B5C3E" />

    {/* Tiny star/spark accents */}
    <path d="M518 76l3 8 8 3-8 3-3 8-3-8-8-3 8-3 3-8Z" fill="#C98D2B" />
    <path d="M84 236l2 6 6 2-6 2-2 6-2-6-6-2 6-2 2-6Z" fill="#BA5836" />
  </svg>
);

export const ProcessIcon: React.FC<{ step: 1 | 2 | 3 | 4 | 5; className?: string }> = ({ step, className }) => {
  switch (step) {
    case 1:
      return (
        <svg className={className} viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <rect x="8" y="14" width="48" height="36" rx="8" fill="#F0DFB7" stroke="#231610" strokeWidth="2.2" />
          <path d="M26 24l16 8-16 8V24Z" fill="#BA5836" stroke="#231610" strokeWidth="2" strokeLinejoin="round" />
          <circle cx="16" cy="22" r="2.2" fill="#231610" />
          <path d="M32 6v12M26 12l6-6 6 6" stroke="#4B5C3E" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    case 2:
      return (
        <svg className={className} viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <path d="M10 16h44v26a6 6 0 0 1-6 6H24l-10 8v-8h-4a6 6 0 0 1-6-6V22a6 6 0 0 1 6-6Z" fill="#F6E6DE" stroke="#231610" strokeWidth="2.2" strokeLinejoin="round" />
          <path d="M18 32v-6M25 38V22M32 34v-10M39 39V21M46 33v-8" stroke="#BA5836" strokeWidth="2.8" strokeLinecap="round" />
        </svg>
      );
    case 3:
      return (
        <svg className={className} viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <rect x="10" y="12" width="44" height="40" rx="8" fill="#E5EADC" stroke="#231610" strokeWidth="2.2" />
          <path d="M16 32c5-8 11-12 16-12s11 4 16 12c-5 8-11 12-16 12s-11-4-16-12Z" fill="#FCF9F3" stroke="#231610" strokeWidth="2" />
          <circle cx="32" cy="32" r="5.5" fill="#4B5C3E" stroke="#231610" strokeWidth="1.8" />
          <circle cx="34" cy="30" r="1.6" fill="#FCF9F3" />
        </svg>
      );
    case 4:
      return (
        <svg className={className} viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <circle cx="24" cy="32" r="15" fill="#F6E6DE" stroke="#BA5836" strokeWidth="2.4" />
          <circle cx="40" cy="32" r="15" fill="#E5EADC" stroke="#4B5C3E" strokeWidth="2.4" fillOpacity="0.82" />
          <path d="M32 21c3.5 3 5.5 6.8 5.5 11s-2 8-5.5 11c-3.5-3-5.5-6.8-5.5-11s2-8 5.5-11Z" fill="#C98D2B" stroke="#231610" strokeWidth="1.8" />
        </svg>
      );
    case 5:
      return (
        <svg className={className} viewBox="0 0 64 64" fill="none" aria-hidden="true">
          <rect x="12" y="10" width="40" height="44" rx="6" fill="#FCF9F3" stroke="#231610" strokeWidth="2.2" />
          <path d="M20 22h24" stroke="#BA5836" strokeWidth="3" strokeLinecap="round" />
          <path d="M20 32h24" stroke="#4B5C3E" strokeWidth="3" strokeLinecap="round" />
          <path d="M20 42h18" stroke="#231610" strokeWidth="3" strokeLinecap="round" />
          <circle cx="46" cy="42" r="5" fill="#C98D2B" stroke="#231610" strokeWidth="1.6" />
        </svg>
      );
  }
};

export const UploadKitchenArt: React.FC<{ className?: string }> = ({ className }) => (
  <svg className={className} viewBox="0 0 220 150" fill="none" aria-hidden="true">
    <ellipse cx="110" cy="126" rx="76" ry="12" fill="#E5D8C3" />
    {/* Film reel + clapperboard inspired cookbook card */}
    <rect x="46" y="34" width="128" height="86" rx="12" fill="#FCF9F3" stroke="#231610" strokeWidth="2.4" />
    <path d="M46 56h128" stroke="#231610" strokeWidth="2.2" />
    <path d="M56 34l12 22M86 34l12 22M116 34l12 22M146 34l12 22" stroke="#BA5836" strokeWidth="5" strokeLinecap="round" />
    {/* Bowl inside frame */}
    <path d="M78 86c2 18 16 26 32 26s30-8 32-26H78Z" fill="#4B5C3E" stroke="#231610" strokeWidth="2" strokeLinejoin="round" />
    <path d="M84 86c8-6 18-6 26 0 10-6 20-6 26 0" stroke="#C98D2B" strokeWidth="2.4" strokeLinecap="round" />
    {/* Upload arrow floating above */}
    <circle cx="164" cy="42" r="18" fill="#BA5836" stroke="#231610" strokeWidth="2.2" />
    <path d="M164 50V34M157 40l7-7 7 7" stroke="#FCF9F3" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

/**
 * Illustrated visual evidence frame thumbnails for each mock segment.
 * Clearly labelled as illustrative vector stand-ins until real OpenCV frames arrive.
 */
export const FrameIllustration: React.FC<{
  frameRef: string | null;
  caption?: string;
}> = ({ frameRef, caption }) => {
  const scene = frameRef ?? 'missing';

  return (
    <svg
      viewBox="0 0 420 220"
      fill="none"
      role="img"
      aria-label={caption ?? (frameRef ? `Illustrative frame ${frameRef}` : 'No visual frame available')}
      style={{ width: '100%', height: 'auto', display: 'block' }}
    >
      <rect width="420" height="220" fill="#EFE7D8" />
      <rect x="10" y="10" width="400" height="200" rx="8" fill="#F7F2E8" stroke="#231610" strokeWidth="1.6" strokeDasharray={scene === 'missing' ? '6 5' : undefined} />

      {scene === 'frame_001' && (
        <g>
          {/* Adding sugar to bowl */}
          <path d="M0 164h420v56H0z" fill="#312018" />
          <ellipse cx="212" cy="142" rx="74" ry="15" fill="#F0DFB7" stroke="#231610" strokeWidth="2" />
          <path d="M138 142c4 36 32 54 74 54s70-18 74-54c-24 10-48 14-74 14s-50-4-74-14Z" fill="#BA5836" stroke="#231610" strokeWidth="2.2" />
          <path d="M294 64l-64 26c-8 4-16-4-14-12 2-6 8-10 14-12l52-24 12 22Z" fill="#D8A07E" stroke="#231610" strokeWidth="2" />
          <path d="M222 80c-14-6-28-2-32 6 8 8 24 8 34 0" fill="#F0DFB7" stroke="#231610" strokeWidth="2" />
          <circle cx="206" cy="104" r="2.6" fill="#FCF9F3" stroke="#231610" strokeWidth="1" />
          <circle cx="198" cy="118" r="2.2" fill="#FCF9F3" stroke="#231610" strokeWidth="1" />
          <circle cx="212" cy="126" r="2.8" fill="#FCF9F3" stroke="#231610" strokeWidth="1" />
          <rect x="64" y="106" width="44" height="62" rx="8" fill="#D6ADA0" stroke="#231610" strokeWidth="2" />
          <rect x="70" y="124" width="32" height="22" rx="3" fill="#FCF9F3" stroke="#231610" strokeWidth="1.2" />
          <text x="86" y="139" textAnchor="middle" fill="#231610" fontSize="8" fontWeight="700" fontFamily="DM Sans, sans-serif">SUGAR</text>
          {/* Bounding box indicator */}
          <rect x="174" y="64" width="76" height="82" rx="4" stroke="#4B5C3E" strokeWidth="1.8" strokeDasharray="5 4" />
          <rect x="174" y="48" width="90" height="16" rx="3" fill="#4B5C3E" />
          <text x="219" y="59" textAnchor="middle" fill="#F7F2E8" fontSize="8.5" fontWeight="700" fontFamily="DM Sans, sans-serif">OBJECT: SUGAR</text>
        </g>
      )}

      {scene === 'frame_002' && (
        <g>
          {/* Stirring batter clockwise with wooden spoon */}
          <path d="M0 164h420v56H0z" fill="#312018" />
          <ellipse cx="210" cy="138" rx="88" ry="22" fill="#F0DFB7" stroke="#231610" strokeWidth="2" />
          <path d="M122 138c2 38 38 60 88 60s86-22 88-60c-30 12-58 18-88 18s-58-6-88-18Z" fill="#4B5C3E" stroke="#231610" strokeWidth="2.2" />
          <path d="M174 136c16-8 56-8 72 2" stroke="#C98D2B" strokeWidth="2.6" strokeLinecap="round" fill="none" />
          <path d="M188 144c14 6 38 4 50-4" stroke="#C98D2B" strokeWidth="2.2" strokeLinecap="round" fill="none" />
          {/* Wooden spoon angled */}
          <path d="M210 138L278 44" stroke="#8C5630" strokeWidth="9" strokeLinecap="round" />
          <path d="M210 138L278 44" stroke="#231610" strokeWidth="2" strokeLinecap="round" />
          {/* Circular motion arrows */}
          <path d="M158 118c18-16 82-18 106-4" stroke="#BA5836" strokeWidth="2.2" strokeDasharray="4 4" fill="none" />
          <path d="M256 106l10 8-12 4" stroke="#BA5836" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <rect x="26" y="24" width="124" height="20" rx="4" fill="#4B5C3E" />
          <text x="88" y="37" textAnchor="middle" fill="#F7F2E8" fontSize="8.5" fontWeight="700" fontFamily="DM Sans, sans-serif">ACTION: STIRRING</text>
        </g>
      )}

      {scene === 'frame_003' && (
        <g>
          {/* Low heat flame dial */}
          <path d="M0 166h420v54H0z" fill="#312018" />
          {/* Stovetop knob */}
          <circle cx="144" cy="116" r="46" fill="#E5D8C3" stroke="#231610" strokeWidth="2.4" />
          <circle cx="144" cy="116" r="32" fill="#231610" />
          <line x1="144" y1="116" x2="122" y2="100" stroke="#F0DFB7" strokeWidth="6" strokeLinecap="round" />
          <text x="144" y="60" textAnchor="middle" fill="#231610" fontSize="10" fontWeight="700" fontFamily="DM Sans, sans-serif">LOW</text>
          <text x="206" y="120" textAnchor="start" fill="#6A5244" fontSize="10" fontWeight="700" fontFamily="DM Sans, sans-serif">MED</text>
          <text x="144" y="180" textAnchor="middle" fill="#F0DFB7" fontSize="10" fontWeight="700" fontFamily="DM Sans, sans-serif">HIGH</text>
          {/* Small blue/saffron flame */}
          <path d="M294 148c-20 0-30-16-24-32 4-10 14-18 24-34 10 16 20 24 24 34 6 16-4 32-24 32Z" fill="#C98D2B" stroke="#231610" strokeWidth="2" />
          <path d="M294 144c-9 0-14-8-11-16 2-5 6-9 11-16 5 7 9 11 11 16 3 8-2 16-11 16Z" fill="#FCF9F3" />
          <rect x="242" y="148" width="104" height="10" rx="3" fill="#4A3529" stroke="#231610" strokeWidth="1.6" />
          <rect x="92" y="24" width="106" height="18" rx="4" fill="#4B5C3E" />
          <text x="145" y="36" textAnchor="middle" fill="#F7F2E8" fontSize="8.5" fontWeight="700" fontFamily="DM Sans, sans-serif">DIAL: SIMMER / LOW</text>
        </g>
      )}

      {scene === 'frame_004' && (
        <g>
          {/* Partially occluded jar — uncertain visual evidence */}
          <path d="M0 166h420v54H0z" fill="#312018" />
          <rect x="176" y="72" width="68" height="96" rx="12" fill="#D6ADA0" stroke="#231610" strokeWidth="2" opacity="0.7" />
          <rect x="184" y="58" width="52" height="16" rx="4" fill="#6A5244" stroke="#231610" strokeWidth="2" />
          {/* Steam / hand blur occluding label */}
          <path d="M132 108c28-14 60 12 96-6s58-4 72 22c-16 22-56 30-98 24-40-6-76-18-70-40Z" fill="#FCF9F3" opacity="0.88" stroke="#C98D2B" strokeWidth="1.8" strokeDasharray="5 4" />
          <rect x="130" y="28" width="160" height="20" rx="4" fill="#C98D2B" />
          <text x="210" y="41" textAnchor="middle" fill="#231610" fontSize="8.5" fontWeight="700" fontFamily="DM Sans, sans-serif">OCCLUDED — LOW CLARITY</text>
          <text x="210" y="132" textAnchor="middle" fill="#6A5244" fontSize="11" fontStyle="italic" fontFamily="Fraunces, serif">Label unreadable</text>
        </g>
      )}

      {scene === 'missing' && (
        <g>
          <circle cx="210" cy="96" r="28" fill="#E5D8C3" stroke="#6A5244" strokeWidth="1.8" strokeDasharray="4 4" />
          <path d="M198 96h24M210 84v24" stroke="#6A5244" strokeWidth="2" transform="rotate(45 210 96)" strokeLinecap="round" />
          <text x="210" y="150" textAnchor="middle" fill="#4A3529" fontFamily="Fraunces, serif" fontSize="15" fontWeight="500">No visual frame attached</text>
          <text x="210" y="170" textAnchor="middle" fill="#786356" fontFamily="DM Sans, sans-serif" fontSize="11">Speech preserved without inventing visual context</text>
        </g>
      )}

      {/* Corner editorial stamp */}
      <rect x="304" y="180" width="98" height="20" rx="4" fill="#231610" opacity="0.82" />
      <text x="353" y="193" textAnchor="middle" fill="#F0DFB7" fontSize="8.5" fontWeight="700" letterSpacing="0.8" fontFamily="DM Sans, sans-serif">
        {frameRef ? `REF: ${frameRef}` : 'NO FRAME REF'}
      </text>
    </svg>
  );
};

export const CookbookCoverEmblem: React.FC = () => (
  <svg viewBox="0 0 80 56" fill="none" aria-hidden="true" style={{ width: 64, height: 'auto' }}>
    <ellipse cx="40" cy="34" rx="22" ry="7" fill="#C98D2B" stroke="#F4E7CF" strokeWidth="1.5" />
    <path d="M18 34c2 12 11 18 22 18s20-6 22-18c-7 4-14 6-22 6s-15-2-22-6Z" fill="#BA5836" stroke="#F4E7CF" strokeWidth="1.5" />
    <path d="M32 22c-2-5 3-8 1-13M42 21c-2-5 3-8 1-13M52 24c-2-4 2-7 1-11" stroke="#F0DFB7" strokeWidth="1.8" strokeLinecap="round" />
  </svg>
);

export const RecipeSketch: React.FC<{ variant: 'chai' | 'halwa' | 'dal' | 'chutney' }> = ({ variant }) => {
  if (variant === 'chai') {
    return (
      <svg viewBox="0 0 180 96" fill="none" aria-hidden="true" style={{ width: '100%', height: 'auto' }}>
        <rect width="180" height="96" rx="8" fill="#EFE7D8" />
        <path d="M56 36h56v26c0 14-12 22-28 22s-28-8-28-22V36Z" fill="#BA5836" stroke="#231610" strokeWidth="2.2" />
        <path d="M112 42h12c8 0 12 6 12 12s-4 12-12 12h-12" stroke="#231610" strokeWidth="2.2" fill="none" />
        <ellipse cx="84" cy="36" rx="28" ry="6" fill="#C98D2B" stroke="#231610" strokeWidth="1.8" />
        <path d="M72 24c-3-6 4-9 1-14M88 22c-3-6 4-9 1-14M102 25c-3-5 3-8 1-12" stroke="#6A5244" strokeWidth="2" strokeLinecap="round" />
      </svg>
    );
  }
  if (variant === 'halwa') {
    return (
      <svg viewBox="0 0 180 96" fill="none" aria-hidden="true" style={{ width: '100%', height: 'auto' }}>
        <rect width="180" height="96" rx="8" fill="#EFE7D8" />
        <ellipse cx="90" cy="68" rx="54" ry="12" fill="#FCF9F3" stroke="#231610" strokeWidth="2" />
        <path d="M54 66c8-28 24-38 36-38s28 10 36 38H54Z" fill="#C98D2B" stroke="#231610" strokeWidth="2.2" />
        <circle cx="80" cy="48" r="2.5" fill="#4B5C3E" />
        <circle cx="96" cy="44" r="2.5" fill="#FCF9F3" />
        <circle cx="102" cy="54" r="2.5" fill="#4B5C3E" />
      </svg>
    );
  }
  if (variant === 'dal') {
    return (
      <svg viewBox="0 0 180 96" fill="none" aria-hidden="true" style={{ width: '100%', height: 'auto' }}>
        <rect width="180" height="96" rx="8" fill="#EFE7D8" />
        <ellipse cx="90" cy="48" rx="46" ry="10" fill="#F0DFB7" stroke="#231610" strokeWidth="2" />
        <path d="M44 48c2 22 20 34 46 34s44-12 46-34c-14 6-30 9-46 9s-32-3-46-9Z" fill="#4B5C3E" stroke="#231610" strokeWidth="2.2" />
        <path d="M74 47c10-4 22 4 32 0" stroke="#BA5836" strokeWidth="2.4" strokeLinecap="round" />
        <path d="M120 38l22-18" stroke="#6A5244" strokeWidth="4" strokeLinecap="round" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 180 96" fill="none" aria-hidden="true" style={{ width: '100%', height: 'auto' }}>
      <rect width="180" height="96" rx="8" fill="#EFE7D8" />
      <path d="M58 44h64l-8 34H66l-8-34Z" fill="#D6ADA0" stroke="#231610" strokeWidth="2.2" strokeLinejoin="round" />
      <ellipse cx="90" cy="44" rx="32" ry="7" fill="#738364" stroke="#231610" strokeWidth="1.8" />
      <path d="M84 36l28-20" stroke="#312018" strokeWidth="7" strokeLinecap="round" />
      <path d="M68 28c6-2 10 2 12 8" stroke="#4B5C3E" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
};
