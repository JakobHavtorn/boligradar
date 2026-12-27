import { useRating, type House } from "./api";
import { Choice } from "./Choice";

/** A rating is a place in this list. */
export const RATING_NAMES = ["No", "Maybe", "Yes"];

const OPTIONS = RATING_NAMES.map((name, value) => ({ value, label: name, content: name }));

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
