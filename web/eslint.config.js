import js from "@eslint/js";
import jsxA11y from "eslint-plugin-jsx-a11y";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["node_modules", "src/server.ts"] },
  js.configs.recommended,
  ...tseslint.configs.strict,
  jsxA11y.flatConfigs.recommended,
  reactHooks.configs.flat.recommended,
  {
    // Every file of the page takes its words from `src/texts`, so that they are in English and Danish.
    // Tests keep their own words. Tickets m8-16 and m8-17 did the work, in parts.
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/**/*.test.*", "src/test/**"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "JSXText[value=/\\p{L}/u]",
          message: "Take the words from texts(), so that they are in English and Danish.",
        },
        {
          selector:
            "JSXAttribute[name.name=/^(aria-label|title|placeholder|alt|label)$/] > Literal[value=/\\p{L}/u]",
          message: "Take the words from texts(), so that they are in English and Danish.",
        },
        {
          // The name of the program is the same in both languages.
          selector:
            "JSXOpeningElement[name.name='SidebarItem'] > JSXAttribute[name.name='name'] > Literal[value=/^(?!Boligradar$)/]",
          message: "Take the words from texts(), so that they are in English and Danish.",
        },
      ],
    },
  },
);
