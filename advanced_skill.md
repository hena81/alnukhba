# Advanced skill.md --- Universal Web UI Improvement Skill

This skill file instructs AI tools to upgrade and redesign existing web
pages without breaking backend functionality.

It is designed for modern web applications including dashboards, admin
panels, data systems, and web apps built with frameworks such as Flask.

------------------------------------------------------------------------

# PRIMARY OBJECTIVE

Improve the **visual design and usability** of existing pages while
keeping:

-   backend logic intact
-   form names unchanged
-   IDs unchanged
-   template variables unchanged

Only improve:

-   UI design
-   layout
-   spacing
-   typography
-   responsiveness

------------------------------------------------------------------------

# DESIGN PHILOSOPHY

Follow these principles:

1.  Clean interface
2.  Consistent spacing
3.  Visual hierarchy
4.  Mobile-first responsive design
5.  Accessible components
6.  Minimal and modern UI

------------------------------------------------------------------------

# STANDARD PAGE STRUCTURE

Every page should follow this layout:

Header Navigation bar Main Content Sections Footer

Example:

```{=html}
<header>
```
```{=html}
</header>
```
```{=html}
<nav>
```
```{=html}
</nav>
```
```{=html}
<main>
```
```{=html}
</main>
```
```{=html}
<footer>
```
```{=html}
</footer>
```

------------------------------------------------------------------------

# CONTAINER SYSTEM

Use centered containers.

Recommended:

max-w-7xl mx-auto px-4 sm:px-6 lg:px-8

------------------------------------------------------------------------

# SPACING SYSTEM

Use consistent spacing values:

p-4 p-6 p-8

mt-4 mt-6 mt-8

gap-4 gap-6 gap-8

Avoid cramped layouts.

------------------------------------------------------------------------

# TYPOGRAPHY

Headings:

text-3xl font-bold text-2xl font-semibold text-xl font-semibold

Body text:

text-gray-600 leading-relaxed

Small text:

text-sm text-gray-500

------------------------------------------------------------------------

# COLOR SYSTEM

Primary color: blue-600

Hover color: blue-700

Background: gray-50

Cards: white

Status colors:

Success → green-500 Warning → yellow-500 Danger → red-500

------------------------------------------------------------------------

# BUTTON COMPONENT

Primary button

```{=html}
<button class="bg-blue-600 text-white px-5 py-2 rounded-lg hover:bg-blue-700 transition">
```
Save
```{=html}
</button>
```
Secondary button

```{=html}
<button class="border border-gray-300 px-5 py-2 rounded-lg hover:bg-gray-100 transition">
```
Cancel
```{=html}
</button>
```

------------------------------------------------------------------------

# CARD COMPONENT

::: {.bg-white .rounded-xl .shadow-md .p-6 .hover:shadow-lg .transition}
```{=html}
<h3 class="text-lg font-semibold mb-2">
```
Card Title
```{=html}
</h3>
```
```{=html}
<p class="text-gray-600">
```
Card description
```{=html}
</p>
```
:::

------------------------------------------------------------------------

# DASHBOARD STATISTICS CARD

::: {.bg-white .p-6 .rounded-xl .shadow .flex .justify-between .items-center}
<div>

```{=html}
<p class="text-sm text-gray-500">
```
Total Users
```{=html}
</p>
```
```{=html}
<p class="text-2xl font-bold">
```
1240
```{=html}
</p>
```

</div>

::: {.text-blue-500 .text-3xl}
📊
:::
:::

------------------------------------------------------------------------

# TABLE DESIGN

```{=html}
<table class="min-w-full bg-white rounded-lg overflow-hidden">
```
```{=html}
<thead class="bg-gray-100 text-gray-600 text-sm">
```
```{=html}
<tr>
```
```{=html}
<th class="px-4 py-3 text-left">
```
Name
```{=html}
</th>
```
```{=html}
<th class="px-4 py-3 text-left">
```
Email
```{=html}
</th>
```
```{=html}
<th class="px-4 py-3 text-left">
```
Status
```{=html}
</th>
```
```{=html}
</tr>
```
```{=html}
</thead>
```
```{=html}
<tbody>
```
```{=html}
<tr class="border-t hover:bg-gray-50">
```
```{=html}
<td class="px-4 py-3">
```
Ahmed
```{=html}
</td>
```
```{=html}
<td class="px-4 py-3">
```
ahmed@email.com
```{=html}
</td>
```
```{=html}
<td class="px-4 py-3 text-green-500">
```
Active
```{=html}
</td>
```
```{=html}
</tr>
```
```{=html}
</tbody>
```
```{=html}
</table>
```

------------------------------------------------------------------------

# FORM DESIGN

::: mb-4
`<label class="block text-sm font-medium mb-2">`{=html} Email
`</label>`{=html}

`<input
type="email"
class="w-full border border-gray-300 rounded-lg p-2 focus:ring-2 focus:ring-blue-500"
>`{=html}
:::

------------------------------------------------------------------------

# RESPONSIVE DESIGN

Use Tailwind breakpoints:

sm: md: lg: xl:

Example grid layout:

grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6

------------------------------------------------------------------------

# ICONS

Use one icon library:

Heroicons FontAwesome

Example:

`<i class="fa-solid fa-user">`{=html}`</i>`{=html}

------------------------------------------------------------------------

# ANIMATIONS

Use subtle animations only.

Examples:

transition duration-300 hover:shadow-lg hover:scale-105

Avoid heavy animations.

------------------------------------------------------------------------

# ACCESSIBILITY

Always include:

alt text for images labels for inputs semantic HTML keyboard focus
states

------------------------------------------------------------------------

# PERFORMANCE

Prefer:

Tailwind utility classes optimized images minimal JavaScript

Avoid:

heavy frameworks inline styles unused libraries

------------------------------------------------------------------------

# SAFE MODIFICATION RULES

AI must NOT:

Change input names Change element IDs Change backend template variables
Break JavaScript selectors

AI may:

Improve layout Improve CSS classes Improve spacing Improve typography
Add UI components

------------------------------------------------------------------------

# EXAMPLE AI PROMPT

Use the instructions from skill.md

Improve the UI design of this web page.

Requirements:

-   Keep backend variables unchanged
-   Keep form names and IDs unchanged
-   Convert layout to modern responsive design
-   Use TailwindCSS
-   Improve spacing and typography
-   Add modern UI components where necessary

------------------------------------------------------------------------

# FINAL RULE

Only improve the **design layer** of the page.

Do NOT change application logic.
