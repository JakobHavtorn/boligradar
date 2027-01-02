import { expect, it } from "vitest";

import { mailto } from "./mail";

it("encodes spaces, line breaks and Danish letters", () => {
  const subject = "Spørgsmål til Prøvevej 1, 8000 Århus (sag 1234567)";
  const body =
    "Hej\n\nJeg er interesseret i boligen på hjørnet.\n\n1. Hvor gammelt er taget?\n\nVenlig hilsen";
  expect(mailto("salg@maegler.example", subject, body)).toBe(
    "mailto:salg@maegler.example?subject=Sp%C3%B8rgsm%C3%A5l%20til%20Pr%C3%B8vevej%201%2C%208000%20" +
      "%C3%85rhus%20(sag%201234567)" +
      "&body=Hej%0A%0AJeg%20er%20interesseret%20i%20boligen%20p%C3%A5%20hj%C3%B8rnet.%0A%0A" +
      "1.%20Hvor%20gammelt%20er%20taget%3F%0A%0AVenlig%20hilsen",
  );
});

it("keeps a plus sign a plus sign, and opens the draft without a recipient", () => {
  expect(mailto(null, "A + B", "C + D")).toBe("mailto:?subject=A%20%2B%20B&body=C%20%2B%20D");
});
