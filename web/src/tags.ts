import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import type { TagBody, TagColour, TagView, TagsView } from "./server";

export type Tag = TagView;
export type { TagColour };

/** The colours that a tag can have, in the order that the page offers them. */
export const TAG_COLOURS: TagColour[] = ["grey", "teal", "blue", "green", "purple", "pink"];

const KEY = ["tags"];
const NO_TAGS: TagsView = { tags: [], homes: {} };

export interface Tags {
  /** The favourite first, then the others by name. */
  all: Tag[];
  /** Undefined until the tags have come. */
  favourite: Tag | undefined;
  /** The tags of a home, in the order of `all`. */
  of: (home: number) => Tag[];
  isFavourite: (home: number) => boolean;
  /** Puts the tag on the home, or takes it away. */
  toggle: (home: number, tag: number) => void;
  /** Puts the tag on the home. It does nothing when the home has it. */
  put: (home: number, tag: number) => void;
  /** Stars the home, or takes the star away. */
  toggleFavourite: (home: number) => void;
  add: (body: TagBody) => Promise<Tag>;
  change: (tag: number, body: TagBody) => Promise<void>;
  remove: (tag: number) => Promise<void>;
  error: Error | null;
}

/**
 * The user's own tags, for all searches. The page asks for all of them once, and a change shows at once,
 * before the server has it, so that starring a home never waits for the list.
 */
export function useTags(): Tags {
  const client = useQueryClient();
  const { data = NO_TAGS, error } = useQuery({ queryKey: KEY, queryFn: () => send<TagsView>("/api/tags") });
  const again = () => client.invalidateQueries({ queryKey: KEY });
  const tagging = useMutation({
    mutationFn: ({ home, tag, isOn }: { home: number; tag: number; isOn: boolean }) =>
      send(`/api/homes/${home}/tags/${tag}`, isOn ? "PUT" : "DELETE"),
    onMutate: ({ home, tag, isOn }) => {
      client.setQueryData<TagsView>(KEY, (now = NO_TAGS) => withTag(now, home, tag, isOn));
    },
    onSettled: again,
  });
  const has = (home: number, tag: number) => data.homes[home]?.includes(tag) ?? false;
  const favourite = data.tags.find((tag) => tag.is_favourite);
  const toggle = (home: number, tag: number) => {
    tagging.mutate({ home, tag, isOn: !has(home, tag) });
  };
  const after = async <T>(made: Promise<T>) => {
    try {
      return await made;
    } finally {
      await again();
    }
  };
  return {
    all: data.tags,
    favourite,
    of: (home) => data.tags.filter((tag) => has(home, tag.id)),
    isFavourite: (home) => favourite !== undefined && has(home, favourite.id),
    toggle,
    put: (home, tag) => {
      tagging.mutate({ home, tag, isOn: true });
    },
    toggleFavourite: (home) => {
      if (favourite) toggle(home, favourite.id);
    },
    add: (body) => after(send<Tag>("/api/tags", "POST", body)),
    change: (tag, body) => after(send(`/api/tags/${tag}`, "PUT", body)),
    remove: (tag) => after(send(`/api/tags/${tag}`, "DELETE")),
    error: tagging.error ?? error,
  };
}

/** The tags with one change, as the server will have them. */
export function withTag(tags: TagsView, home: number, tag: number, isOn: boolean): TagsView {
  const before = tags.homes[home] ?? [];
  const after = isOn ? [...new Set([...before, tag])] : before.filter((one) => one !== tag);
  const all: [string, number[]][] = [
    ...Object.entries(tags.homes).filter(([id]) => id !== String(home)),
    [String(home), after],
  ];
  const homes = Object.fromEntries(all.filter(([, ids]) => ids.length > 0));
  const change = after.length - before.length;
  return {
    tags: tags.tags.map((one) => ({ ...one, homes: one.id === tag ? one.homes + change : one.homes })),
    homes,
  };
}
