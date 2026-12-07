import { h } from "vue";
import type { Theme } from "vitepress";
import DefaultTheme from "vitepress/theme-without-fonts";
import BlogPostHeader from "./BlogPostHeader.vue";
import HomePipeline from "./HomePipeline.vue";
import ImageLightbox from "./ImageLightbox.vue";
import LikeC4Diagram from "./LikeC4Diagram.vue";
import RepositoryNotice from "./RepositoryNotice.vue";
import RoadmapLine from "./RoadmapLine.vue";
import SlideShow from "./SlideShow.vue";
import "./fonts.css";
import "./custom.css";

export default {
  extends: DefaultTheme,
  Layout: () =>
    h(DefaultTheme.Layout, null, {
      "home-hero-after": () => h(HomePipeline),
      "doc-before": () => h(BlogPostHeader),
      "layout-bottom": () => h(ImageLightbox),
    }),
  enhanceApp({ app }) {
    // usable inside Markdown pages as <HomePipeline compact />
    app.component("HomePipeline", HomePipeline);
    app.component("LikeC4Diagram", LikeC4Diagram);
    app.component("RepositoryNotice", RepositoryNotice);
    app.component("RoadmapLine", RoadmapLine);
    app.component("SlideShow", SlideShow);
  },
} satisfies Theme;
