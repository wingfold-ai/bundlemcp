# Spec Delta

## ADDED Requirements

### Requirement: DOC-23 Slideshows recorded by end-to-end tests
An end-to-end test of the admin app MAY be marked as a slideshow by tagging it `@slideshow`. While a slideshow test
runs, it SHALL record the task it drives as a slideshow: an ordered list of chapter headings, narration and shots,
where each shot is a screenshot of the browser with a caption, the page's path, and either the box of the element
about to be clicked or typed into (an approach shot) or the boxes and labels of what to look at (an outcome shot).
The caption calls that record a shot SHALL also perform and assert the step: a click or entry waits for its target to
be visible, an outcome shot waits for the element its caption describes, and a highlight that is not on screen fails
the test. The same calls in a test without the tag SHALL act and assert identically and record nothing, so error-path
and edge-case tests are written the same way and are never published.

- **Identity:** a slideshow is named by the slug of its scenario in the end-to-end scenario map; renaming the slug
  renames the slideshow.
- **Failure is loud:** a slideshow test SHALL fail on any 5xx response from the gateway or the web app unless it
  declares that response as provoked on purpose. A recording counts as passed only when its test passed; a failed run
  leaves its recording marked as not passed.
- **Stable content:** a slideshow test SHALL use presentable, fixed names for what it creates (no timestamps or
  random suffixes), remove what it created before and after it runs, and declare the parts of the screen whose
  content changes from run to run by itself (generated keys, dates) as volatile.
- **Captions** are documentation for an operator: they name buttons and pages as the app labels them, say what to do
  on an approach shot and what happened on an outcome shot, and name no test id, component or requirement code.

#### Scenario: A passing slideshow test leaves a recording
- **WHEN** the slideshow test that registers an upstream server passes
- **THEN** its recording holds a manifest listing every caption in order and one screenshot per distinct screen,
  and is marked as passed

#### Scenario: A highlight that is not on screen fails the test
- **WHEN** a slideshow step highlights an element that the page does not show
- **THEN** the test fails at that step and its recording is not marked as passed

#### Scenario: An untagged test records nothing
- **WHEN** an end-to-end test without the `@slideshow` tag uses the same caption calls
- **THEN** it clicks, types and asserts as a slideshow test would, and writes no recording

### Requirement: DOC-24 A variant per color scheme
Every slideshow test SHALL run once with the browser in light color scheme and once in dark, and SHALL record one
variant per scheme, each with its own screenshots and manifest. Both runs assert every step; a slideshow is published
only in a scheme whose run passed.

#### Scenario: Both variants are recorded
- **WHEN** the end-to-end suite runs the slideshow tests
- **THEN** each slideshow has a light and a dark recording whose screenshots show the admin app in that scheme

### Requirement: DOC-25 Publishing recorded slideshows
A publish step SHALL copy into the documentation site every recorded variant that passed and whose slideshow a docs
page embeds, with its screenshots in a compressed web image format. A screenshot that looks the same as the one already
published at the same position SHALL keep the published file unchanged; "looks the same" ignores the variant's
volatile parts, text anti-aliasing and differences of a few pixels, and catches a changed word, number or icon. A
variant whose run failed SHALL keep its published files. A published slideshow that no page embeds any more, and a
screenshot a slideshow no longer has, SHALL be removed.

CI SHALL keep the recordings of every end-to-end run as a downloadable artifact, and SHALL turn the recordings of a run
on the default branch into a single pull request that updates the published slideshows; with no visible change it opens
none.

The hermetic test suite SHALL fail when a docs page embeds a slideshow that is not published in both color schemes,
when a published manifest names a screenshot that does not exist, when a published manifest does not belong to a
scenario of the end-to-end scenario map, or when a published slideshow is embedded by no page.

#### Scenario: An unchanged screen keeps its file
- **WHEN** a new recording's screenshot differs from the published one only inside a volatile box
- **THEN** publishing leaves the published screenshot byte for byte unchanged

#### Scenario: A changed label replaces the screenshot
- **WHEN** a button's label changed in the admin app and the slideshow is recorded again
- **THEN** publishing replaces the screenshots that show the button

#### Scenario: An embedded slideshow that was never published
- **WHEN** a docs page embeds a slideshow whose dark variant is not published
- **THEN** the hermetic test suite fails and names the page and the slideshow

### Requirement: DOC-26 The slideshow player
A docs page SHALL embed a published slideshow by its slug. The player SHALL show, inside a browser frame whose address
bar reads the shot's path, the current screenshot with a cursor that glides to the target of each approach shot and
pulsing outlines with labels around the highlights of outcome shots, and on it the current chapter, narration and
caption as text, placed at the top or the bottom so it covers less of the target and the highlights. The text SHALL
type in, and the text a step fills into a field SHALL type into that field once the cursor has reached it, except a
password field's, which is never recorded; under reduced motion both SHALL show at once. It SHALL offer
previous, play / pause and next, a step count, the arrow keys and a horizontal swipe, and a list of every step that
jumps to it. It SHALL show the variant of the reader's color scheme and switch when the reader switches the site's
theme. It SHALL play by itself only while in view, stop at the last step, never play by itself when the reader prefers
reduced motion, and stop playing for good once the reader uses a control.

#### Scenario: The player follows the site's theme
- **WHEN** a reader switches the documentation site from light to dark on a page with a slideshow
- **THEN** the player shows the same step from the dark recording

#### Scenario: Reduced motion
- **WHEN** a reader whose system prefers reduced motion opens a page with a slideshow
- **THEN** the player shows the first step and does not advance until the reader asks it to

### Requirement: DOC-27 The manage guides show their tasks as slideshows
The guides for upstream servers, bundles, endpoints and the inspector SHALL each embed a slideshow of their main task,
recorded by a slideshow test: registering an upstream server and seeing its tools, composing a bundle from upstream
servers, publishing a bundle through an endpoint with an API key, and calling a tool in the inspector. The contributor
documentation SHALL describe how to write, run and publish a slideshow test.

#### Scenario: The bundles guide shows composing a bundle
- **WHEN** a reader opens `/manage/bundles`
- **THEN** the page plays the slideshow of composing a bundle, recorded from the admin app
