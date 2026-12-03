<script setup lang="ts">
// Timeline for the MCP sessions post. Its one statement: the protocol dropped
// sessions in July 2026 and clients move one by one, so a server that wants
// every client offers both kinds of version in the gap. Two bars on one time
// axis, protocol above clients, with the gap shaded across both. Colours follow
// the post's badges: amber for the handshake versions, grey for the stateless
// ones; teal stays reserved for bundlemcp. Below 640px it becomes a list.

const start = Date.parse("2026-01-01");
const end = Date.parse("2026-12-31");
const at = (date: string) => ((Date.parse(date) - start) / (end - start)) * 100;

const removed = at("2026-07-28");
const firstMove = at("2026-09-16");
const today = at("2026-12-03");

const notes = [
  { left: at("2026-07-31"), date: "31 Jul 2026", text: "Zuplo: Claude's apps and VS Code on handshake" },
  { left: at("2026-09-16"), date: "16 Sep 2026", text: "Claude Code negotiates 2026-07-28 by default" },
  { left: at("2026-09-21"), date: "21 Sep 2026", text: "Cursor: “no timeline” for 2026-07-28" },
];
</script>

<template>
  <figure class="revision-timeline">
    <p class="headline">
      The protocol dropped sessions in July 2026. Clients follow one by one.
    </p>

    <div class="chart" aria-hidden="true">
      <div class="gap" :style="{ left: removed + '%', right: 0 }">
        <span>to reach every client, servers offer both kinds</span>
      </div>

      <div class="row">
        <span class="row-name">Protocol</span>
        <div class="bar">
          <div class="segment session" :style="{ left: 0, width: removed + '%' }">
            handshake <small>since 2025-03-26</small>
          </div>
          <div class="segment stateless" :style="{ left: removed + '%', right: 0 }">stateless</div>
        </div>
      </div>

      <div class="row">
        <span class="row-name">Clients</span>
        <div class="bar">
          <div class="segment session" :style="{ left: 0, width: firstMove + '%' }">handshake only</div>
          <div
            class="segment mixed"
            :style="{ left: firstMove + '%', width: today - firstMove + '%' }"
            title="Some clients moved, most made no public statement"
          >some moved</div>
          <span v-for="n in notes" :key="n.date" class="dot" :style="{ left: n.left + '%' }" />
        </div>
      </div>

      <div class="notes">
        <div
          v-for="(n, i) in notes"
          :key="n.date"
          class="note"
          :class="'row-' + i"
          :style="{ left: n.left + '%' }"
        >
          <strong>{{ n.date }}</strong>{{ n.text }}
        </div>
      </div>

      <div class="axis">
        <span class="tick first" style="left: 0">Jan 2026</span>
        <span class="tick strong" :style="{ left: removed + '%' }">28 Jul</span>
        <span class="tick" :style="{ left: today + '%' }">3 Dec</span>
      </div>
    </div>

    <ul class="list">
      <li class="session"><strong>2025-03-26 to 2025-11-25</strong> Three handshake versions, all with sessions</li>
      <li class="stateless"><strong>2026-07-28</strong> The stateless version drops sessions</li>
      <li v-for="n in notes" :key="n.date"><strong>{{ n.date }}</strong> {{ n.text }}</li>
      <li><strong>Until the clients move</strong> To reach every client, servers offer both kinds</li>
    </ul>
  </figure>
</template>

<style scoped>
.revision-timeline {
  margin: 24px 0 32px;
  padding: 20px 20px 16px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 12px;
  background: var(--vp-c-bg-soft);
}
.headline {
  margin: 0 0 20px;
  font-weight: 600;
  color: var(--vp-c-text-1);
}
.chart {
  position: relative;
  margin-left: 72px;
  padding-top: 26px;
}
/* the gap, shaded behind both bars */
.gap {
  position: absolute;
  top: 0;
  bottom: 194px;
  border-left: 2px solid var(--vp-c-text-2);
  background: repeating-linear-gradient(-45deg, var(--vp-c-default-soft) 0 6px, transparent 6px 12px);
  border-radius: 0 6px 6px 0;
}
.gap span {
  position: absolute;
  top: 3px;
  left: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--vp-c-text-1);
  white-space: nowrap;
}
.row {
  position: relative;
  height: 30px;
  margin-bottom: 14px;
}
.row-name {
  position: absolute;
  left: -72px;
  top: 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--vp-c-text-2);
}
.bar {
  position: relative;
  height: 100%;
}
.segment {
  position: absolute;
  top: 0;
  bottom: 0;
  padding: 0 10px;
  border-radius: 6px;
  font-size: 12.5px;
  font-weight: 600;
  line-height: 30px;
  white-space: nowrap;
  overflow: hidden;
}
.segment small {
  font-weight: 400;
  opacity: 0.8;
}
/* the same colours as the post's badges */
.segment.session {
  background: var(--vp-badge-warning-bg);
  color: var(--vp-badge-warning-text);
}
.segment.stateless {
  background: var(--vp-badge-info-bg);
  color: var(--vp-badge-info-text);
}
.segment.mixed {
  /* the label sits right, clear of the dots at the segment's start */
  text-align: right;
  color: var(--vp-c-text-2);
  font-weight: 400;
  background: repeating-linear-gradient(90deg, var(--vp-badge-warning-bg) 0 8px, var(--vp-badge-info-bg) 8px 16px);
}
.dot {
  position: absolute;
  top: 50%;
  width: 10px;
  height: 10px;
  margin: -5px 0 0 -5px;
  border-radius: 50%;
  background: var(--vp-c-text-1);
  border: 2px solid var(--vp-c-bg-soft);
}
.notes {
  position: relative;
  height: 174px;
}
.note {
  position: absolute;
  width: 230px;
  transform: translateX(-100%);
  padding-right: 10px;
  text-align: right;
  font-size: 12.5px;
  line-height: 1.35;
  color: var(--vp-c-text-2);
}
.note strong {
  display: block;
  color: var(--vp-c-text-1);
}
.note.row-0 {
  top: -6px;
}
.note.row-1 {
  top: 48px;
}
.note.row-2 {
  top: 102px;
}
.axis {
  position: relative;
  height: 20px;
  border-top: 1px solid var(--vp-c-divider);
}
.tick {
  position: absolute;
  top: 4px;
  font-size: 12px;
  color: var(--vp-c-text-3);
  white-space: nowrap;
  transform: translateX(-50%);
}
.tick.first {
  transform: none;
}
/* the release of 2026-07-28, not a bundlemcp mark */
.tick.strong {
  color: var(--vp-c-text-1);
  font-weight: 600;
}
.list {
  display: none;
}
@media (max-width: 640px) {
  .chart {
    display: none;
  }
  .list {
    display: block;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .list li {
    margin: 0;
    padding: 6px 0;
    font-size: 14px;
    color: var(--vp-c-text-2);
    border-top: 1px solid var(--vp-c-divider);
  }
  .list li strong {
    display: block;
    color: var(--vp-c-text-1);
  }
  .list li.session strong {
    color: var(--vp-badge-warning-text);
  }
  .list li.stateless strong {
    color: var(--vp-badge-info-text);
  }
}
</style>
