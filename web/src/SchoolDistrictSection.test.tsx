import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { House, SchoolDistrict } from "./api";
import { SchoolDistrictSection } from "./NeighbourhoodSection";
import { house, row } from "./test/fakeApi";

const district = (school: string, first_grade: string, last_grade: string): SchoolDistrict => ({
  school,
  first_grade,
  last_grade,
  starts_at: 0,
});

function show(districts: SchoolDistrict[] | null, isChecked = true) {
  const home: House = house(row(1));
  const school_district = isChecked
    ? {
        looked_up: "2026-12-30T10:00:00Z",
        found: districts && { districts },
        credit: "Skoledistrikter: GeoFA",
      }
    : null;
  render(
    <SchoolDistrictSection house={{ ...home, surroundings: { ...home.surroundings, school_district } }} />,
  );
}

describe("the school district of a home", () => {
  it("names the schools of each district with their grades, and the credit", () => {
    show([
      district("Opdigtet Skole", "0. klasse", "6. klasse"),
      district("Ældre Skole", "7. klasse", "9. klasse"),
    ]);
    expect(screen.getByText("Opdigtet Skole")).toBeTruthy();
    expect(screen.getByText("7. klasse to 9. klasse")).toBeTruthy();
    expect(screen.getByText(/Skoledistrikter: GeoFA/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "terms" })).toBeTruthy();
  });

  it("says when the home is in no district, and never that it has no school", () => {
    show([]);
    expect(
      screen.getByText("The home is in no school district in the register of the municipality."),
    ).toBeTruthy();
    expect(screen.queryByText(/has no school/)).toBeNull();
  });

  it("says not checked when the register did not answer", () => {
    show(null, false);
    expect(screen.getByText("Not checked.")).toBeTruthy();
  });
});
