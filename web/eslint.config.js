import js from "@eslint/js";
import jsxA11y from "eslint-plugin-jsx-a11y";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["node_modules"] },
  js.configs.recommended,
  ...tseslint.configs.strict,
  jsxA11y.flatConfigs.recommended,
  reactHooks.configs.flat.recommended,
  {
    // The files that take all their words from `src/texts`. Each new part in two languages joins the list,
    // until the list is all of `src`. See ticket m8-17.
    files: [
      "src/Sidebar.tsx",
      "src/SidebarItem.tsx",
      "src/WindowBack.tsx",
      "src/LanguageChoice.tsx",
      "src/LanguageRoot.tsx",
      "src/speech.ts",
      "src/answerForm.ts",
    ],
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
      ],
    },
  },
);
