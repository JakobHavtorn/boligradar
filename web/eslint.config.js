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
    // The files that take all their words from `src/texts`. Each new part in two languages joins the list,
    // until the list is all of `src`. See tickets m8-16 and m8-17.
    files: [
      "src/Sidebar.tsx",
      "src/SidebarItem.tsx",
      "src/ActivityButton.tsx",
      "src/ChatPlaces.tsx",
      "src/WindowBack.tsx",
      "src/LanguageChoice.tsx",
      "src/LanguageRoot.tsx",
      "src/speech.ts",
      "src/answerForm.ts",
      "src/TagControls.tsx",
      "src/MarkChoice.tsx",
      // The page of one home (m8-16).
      "src/HomePage.tsx",
      "src/homeParts.tsx",
      "src/PageContents.tsx",
      "src/Failures.tsx",
      "src/KeyFacts.tsx",
      "src/NewsTags.tsx",
      "src/PhotoSection.tsx",
      "src/PickControls.tsx",
      "src/RedFlags.tsx",
      "src/ScoreBar.tsx",
      "src/AddressSection.tsx",
      "src/AssessmentSection.tsx",
      "src/ComparisonSection.tsx",
      "src/CostSection.tsx",
      "src/DocumentSection.tsx",
      "src/HomeFacts.tsx",
      "src/ParkingSection.tsx",
      "src/LandSection.tsx",
      "src/ListingSection.tsx",
      "src/NeighbourhoodSection.tsx",
      "src/TripSection.tsx",
      "src/NoteSection.tsx",
      "src/PriceHistory.tsx",
      "src/ReadingSection.tsx",
      "src/SalesSection.tsx",
      "src/ScoreDetails.tsx",
      "src/SurroundingsSection.tsx",
      "src/ValuationSection.tsx",
      "src/ViewingSection.tsx",
      "src/LocalPlans.tsx",
      "src/FactForm.tsx",
      "src/SeenFacts.tsx",
      "src/PriceHistogram.tsx",
      "src/FieldValue.tsx",
      "src/Origin.tsx",
      "src/OtherValues.tsx",
      "src/RegisterDiffers.tsx",
      "src/RegisterPart.tsx",
      "src/Help.tsx",
      "src/map/HomeMap.tsx",
      // The chat about a home, its answers and what it rests on.
      "src/HomeConversation.tsx",
      "src/Conversation.tsx",
      "src/ChatBox.tsx",
      "src/Frame.tsx",
      "src/AnswerText.tsx",
      "src/AnswerTable.tsx",
      "src/Sources.tsx",
      "src/CopyAnswer.tsx",
      "src/ReadAloud.tsx",
      "src/answerCopy.ts",
      "src/ask.ts",
      // Helpers whose words the home page shows.
      "src/comparison.ts",
      "src/documents.ts",
      "src/risks.ts",
      "src/noise.ts",
      "src/unknown.ts",
      "src/wishes.ts",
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
