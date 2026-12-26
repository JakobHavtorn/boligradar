import type { CSSProperties } from "react";

import type { Evaluation, Field, Group, Search } from "../api";
import { GROUP_NAMES, newWish, NORMAL_WEIGHT, withWishes } from "../wishes";
import { AddMenu } from "./AddMenu";
import { Section } from "./Section";
import { WeightDots } from "./WeightDots";
import { WishBox } from "./WishBox";

interface Props {
  search: Search;
  fields: Map<string, Field>;
  evaluation: Evaluation | undefined;
  onChange: (search: Search) => void;
  /** Called before a new box appears, so that it can take the focus. */
  onAdd: (field: Field) => void;
}

/** The wishes, by group. A group is as wide as its wishes need, on the grid that all sections share. */
export function WishSection({ search, fields, evaluation, onChange, onAdd }: Props) {
  const wishes = search.wishes.flatMap((wish, index) => {
    const field = fields.get(wish.field);
    return field ? [{ wish, field, index }] : [];
  });
  const groups = (Object.keys(GROUP_NAMES) as Group[])
    .map((group) => ({ group, own: wishes.filter(({ field }) => field.group === group) }))
    .filter(({ own }) => own.length > 0);
  const wished = new Set(search.wishes.map((wish) => wish.field));
  return (
    <Section
      title="Nice to have"
      text="Wishes give the score. More dots count more."
      action={
        <AddMenu
          label="Add a wish"
          onAdd={(key) => {
            const field = fields.get(key);
            if (!field) return;
            onAdd(field);
            onChange(withWishes(search, [...search.wishes, newWish(field)]));
          }}
        >
          {(Object.keys(GROUP_NAMES) as Group[]).map((group) => {
            const free = [...fields.values()].filter(
              (field) => field.group === group && !wished.has(field.key),
            );
            return (
              free.length > 0 && (
                <optgroup key={group} label={GROUP_NAMES[group]}>
                  {free.map((field) => (
                    <option key={field.key} value={field.key}>
                      {field.label}
                    </option>
                  ))}
                </optgroup>
              )
            );
          })}
        </AddMenu>
      }
    >
      <div className="boxes wishes">
        {groups.map(({ group, own }) => (
          <div className="wish-group" key={group} style={{ "--wishes": own.length } as CSSProperties}>
            <div className="row wish-group-head">
              <h3>{GROUP_NAMES[group]}</h3>
              <WeightDots
                of={`the group ${GROUP_NAMES[group]}`}
                value={search.group_weights[group] ?? NORMAL_WEIGHT}
                onChange={(weight) => {
                  onChange({ ...search, group_weights: { ...search.group_weights, [group]: weight } });
                }}
              />
            </div>
            {own.map(({ wish, field, index }) => (
              <WishBox
                key={wish.field}
                field={field}
                wish={wish}
                distribution={evaluation?.distributions[wish.field]}
                onChange={(changed) => {
                  onChange({ ...search, wishes: search.wishes.with(index, changed) });
                }}
                onRemove={() => {
                  onChange(withWishes(search, search.wishes.toSpliced(index, 1)));
                }}
              />
            ))}
          </div>
        ))}
      </div>
    </Section>
  );
}
