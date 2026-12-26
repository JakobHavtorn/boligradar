import { useRating, type House } from "./api";
import { Choice } from "./Choice";

const OPTIONS = [
  { value: 0, label: "No", content: "No" },
  { value: 1, label: "Maybe", content: "Maybe" },
  { value: 2, label: "Yes", content: "Yes" },
];

/** What each person in the household thinks of a home. A second press on a choice takes it back. */
export function Ratings({ search, house }: { search: number; house: House }) {
  const rating = useRating(search, house.id);
  const people = Object.entries(house.ratings);
  if (people.length === 0) return null;
  return (
    <section>
      <h2>What we think</h2>
      {people.map(([person, given]) => (
        <div className="row rating" key={person}>
          <span>{person}</span>
          <Choice
            label={`Rating by ${person}`}
            className="buttons"
            options={OPTIONS}
            value={given}
            onChange={(value) => {
              rating.mutate({ person, rating: value === given ? null : value });
            }}
          />
        </div>
      ))}
      {rating.error && <p role="alert">Cannot store the rating. {rating.error.message}</p>}
    </section>
  );
}
