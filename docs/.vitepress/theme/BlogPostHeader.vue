<script setup lang="ts">
// Above every blog post: the way back to the index, the title, the summary, the
// date and the author line. Posts carry no heading of their own; the title and
// the summary (the standfirst a news article opens with) are the frontmatter's.
import { computed } from "vue";
import { useData, withBase } from "vitepress";
import { formatPostDate } from "./post-date";

const { frontmatter, page } = useData();
const isPost = computed(() => {
  const path = page.value.relativePath;
  return /^blog\/[^/]+\.md$/.test(path) && path !== "blog/index.md";
});
</script>

<template>
  <header v-if="isPost" class="vp-doc blog-post-header">
    <a class="back" href="/blog/">← All posts</a>
    <h1>{{ frontmatter.title }}</h1>
    <p v-if="frontmatter.summary" class="summary">{{ frontmatter.summary }}</p>
    <p class="meta">
      <span v-if="frontmatter.draft" class="draft">Draft</span>
      <time v-if="frontmatter.date" :datetime="frontmatter.date">{{
        formatPostDate(frontmatter.date)
      }}</time>
      <template v-if="frontmatter.author">
        <span aria-hidden="true"> · </span>
        <a v-if="frontmatter.authorLink" :href="frontmatter.authorLink" rel="author" target="_blank">{{
          frontmatter.author
        }}</a>
        <span v-else>{{ frontmatter.author }}</span>
      </template>
    </p>
    <!-- closes the header off from the post: line, bundle mark, line -->
    <div class="divider" aria-hidden="true">
      <img :src="withBase('/logo-mark.svg')" alt="" />
    </div>
  </header>
</template>

<style scoped>
.blog-post-header {
  margin-bottom: 32px;
}
.blog-post-header h1 {
  margin-top: 8px;
}
.back {
  font-size: 14px;
  font-weight: 500;
  text-decoration: none;
}
.summary {
  margin: 14px 0 0;
  max-width: 640px;
  font-size: 17px;
  line-height: 1.6;
  color: var(--vp-c-text-1);
}
.meta {
  margin: 16px 0 0;
  color: var(--vp-c-text-2);
  font-size: 15px;
}
.divider {
  display: flex;
  align-items: center;
  gap: 14px;
  margin: 28px 0 0;
}
.divider::before,
.divider::after {
  content: "";
  flex: 1;
  height: 1px;
  background: var(--vp-c-divider);
}
.divider img {
  width: 26px;
  height: auto;
  opacity: 0.85;
}
.draft {
  margin-right: 8px;
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--vp-c-warning-soft);
  color: var(--vp-c-warning-1);
  font-size: 13px;
  font-weight: 600;
}
</style>
