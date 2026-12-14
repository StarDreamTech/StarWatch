<script setup lang="ts">
import { useId } from 'vue'

withDefaults(
  defineProps<{
    size?: number
    animated?: boolean
  }>(),
  {
    size: 34,
    animated: true,
  },
)

const uid = useId()
</script>

<template>
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="20 20 472 472"
    :width="size"
    :height="size"
    class="sw-brand-logo"
    :class="{ 'is-animated': animated }"
    aria-hidden="true"
  >
    <defs>
      <linearGradient :id="`${uid}-bg`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#0E2248" />
        <stop offset="55%" stop-color="#081229" />
        <stop offset="100%" stop-color="#040814" />
      </linearGradient>
      <radialGradient :id="`${uid}-glow`" cx="68%" cy="28%" r="65%">
        <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.28" />
        <stop offset="55%" stop-color="#38BDF8" stop-opacity="0.12" />
        <stop offset="100%" stop-color="#040814" stop-opacity="0" />
      </radialGradient>
      <linearGradient :id="`${uid}-rim`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#7DD3FC" stop-opacity="0.55" />
        <stop offset="50%" stop-color="#2DD4BF" stop-opacity="0.24" />
        <stop offset="100%" stop-color="#6366F1" stop-opacity="0.28" />
      </linearGradient>
      <linearGradient :id="`${uid}-sweep`" x1="0.18" y1="0.82" x2="0.95" y2="0.12">
        <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.04" />
        <stop offset="52%" stop-color="#38BDF8" stop-opacity="0.32" />
        <stop offset="100%" stop-color="#2DD4BF" stop-opacity="0.74" />
      </linearGradient>
      <linearGradient :id="`${uid}-ring`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#7DD3FC" />
        <stop offset="100%" stop-color="#3B82F6" />
      </linearGradient>
      <linearGradient :id="`${uid}-star`" x1="0.2" y1="0" x2="0.8" y2="1">
        <stop offset="0%" stop-color="#FFFFFF" />
        <stop offset="65%" stop-color="#E0F2FE" />
        <stop offset="100%" stop-color="#7DD3FC" />
      </linearGradient>
    </defs>

    <rect x="20" y="20" width="472" height="472" rx="116" :fill="`url(#${uid}-bg)`" />
    <rect x="20" y="20" width="472" height="472" rx="116" :fill="`url(#${uid}-glow)`" />
    <rect
      x="24"
      y="24"
      width="464"
      height="464"
      rx="112"
      fill="none"
      :stroke="`url(#${uid}-rim)`"
      stroke-width="5"
    />

    <circle
      cx="256"
      cy="256"
      r="168"
      fill="none"
      :stroke="`url(#${uid}-ring)`"
      stroke-opacity="0.42"
      stroke-width="11"
    />
    <circle
      cx="256"
      cy="256"
      r="116"
      fill="none"
      stroke="#38BDF8"
      stroke-opacity="0.28"
      stroke-width="5.5"
      stroke-dasharray="22 16"
    />

    <g stroke="#7DD3FC" stroke-opacity="0.58" stroke-width="7" stroke-linecap="round">
      <line x1="256" y1="74" x2="256" y2="96" />
      <line x1="256" y1="416" x2="256" y2="438" />
      <line x1="74" y1="256" x2="96" y2="256" />
      <line x1="416" y1="256" x2="438" y2="256" />
    </g>

    <g transform="translate(256 256)">
      <g class="sw-rotor">
        <path
          d="M 0 0 L 11.7 -167.6 A 168 168 0 0 1 153.5 -68.3 Z"
          :fill="`url(#${uid}-sweep)`"
        />
        <line
          x1="0"
          y1="0"
          x2="153.5"
          y2="-68.3"
          stroke="#5EEAD4"
          stroke-width="9"
          stroke-linecap="round"
        />
      </g>
    </g>

    <g transform="translate(348 162)">
      <circle class="sw-halo" cx="0" cy="0" r="29" fill="#34D399" fill-opacity="0.3" />
      <circle class="sw-dot" cx="0" cy="0" r="15" fill="#6EE7B7" />
    </g>

    <circle
      cx="256"
      cy="256"
      r="64"
      fill="#071229"
      stroke="#38BDF8"
      stroke-opacity="0.48"
      stroke-width="5.5"
    />
    <path
      d="M256 172c9.5 53 31 74.5 84 84-53 9.5-74.5 31-84 84-9.5-53-31-74.5-84-84 53-9.5 74.5-31 84-84Z"
      :fill="`url(#${uid}-star)`"
    />
    <circle cx="110" cy="116" r="5" fill="#7DD3FC" fill-opacity="0.68" />
    <circle cx="122" cy="392" r="4.5" fill="#38BDF8" fill-opacity="0.52" />
  </svg>
</template>

<style scoped>
.sw-brand-logo {
  display: block;
  flex-shrink: 0;
}

@keyframes sw-logo-spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

@keyframes sw-logo-halo {
  0%,
  100% {
    transform: scale(1.15);
    opacity: 0.9;
  }
  25% {
    transform: scale(1.38);
    opacity: 0.28;
  }
  88% {
    transform: scale(0.75);
    opacity: 0.12;
  }
  94.5% {
    transform: scale(1.08);
    opacity: 1;
  }
}

@keyframes sw-logo-dot {
  0%,
  100% {
    transform: scale(1.04);
    opacity: 1;
  }
  40% {
    transform: scale(0.94);
    opacity: 0.78;
  }
  90% {
    transform: scale(0.88);
    opacity: 0.52;
  }
  94.5% {
    transform: scale(1.16);
    opacity: 1;
  }
}

.is-animated .sw-rotor {
  animation: sw-logo-spin 6s linear infinite;
}

.is-animated .sw-halo {
  animation: sw-logo-halo 6s ease-out infinite;
}

.is-animated .sw-dot {
  animation: sw-logo-dot 6s ease-out infinite;
}

@media (prefers-reduced-motion: reduce) {
  .is-animated .sw-rotor,
  .is-animated .sw-halo,
  .is-animated .sw-dot {
    animation: none;
  }
}
</style>
