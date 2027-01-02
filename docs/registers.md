# Registers

What the public registers add to a home: where it is, its buildings and land, its earlier sales, its local plans and its risks.

## The keys

Boligradar finds each home in the official address register, to know where it is. This needs a free key for [Datafordeler](https://datafordeler.dk), where the state gives out its registers. A second free key, for [Dataforsyningen](https://dataforsyningen.dk), adds the aerial photos of the map. Without a key, everything else works. The page "Keys" holds a card for each.

### The key for public registers

1. Create a user on [portal.datafordeler.dk](https://portal.datafordeler.dk/hjem). An e-mail address is enough. The [official guide](https://datafordeler.dk/media/jajckqtc/guide-til-brugeroprettelse-paa-datafordeler-administration.pdf) shows each step.
2. Create an IT-system there, and an API key for it. Copy the key at once, because the site shows it only one time.
3. Press "Keys" at the top of the page, and add the key there. Name the day when you made it.
4. A new key works after about 15 minutes. Then press "Test".

A key lasts 2 years. The page warns 30 days before it ends, and when it no longer works. When you replace a key, the old one stays in use until the new one works. "Test" also tells whether the key or the service is the problem.

The same key gives the borders of your regions for the map. It also tells which postcodes a region touches that you draw on the map. Datafordeler gets the postcodes and municipalities of your searches, the roads where the homes are, and the shapes that you draw. It gets no budget, limit or score.

### The key for aerial photos

1. Create a user on dataforsyningen.dk. It is free.
2. Under "API keys" on [auth.dataforsyningen.dk](https://auth.dataforsyningen.dk/manage/keys), create one and give it access to webservices. Copy the key at once, because the site shows it only one time.
3. Add it on the "Keys" page, and name the day when you made it.

A key of a user account lasts 14 days, and up to 2 years under an organisation. The page warns you when half of its life is over. Without the key, the map works as before, without aerial photos.

Each key lies in a file of its own in the data folder, which only you can read. The page shows only its last characters. A file `datafordeler-key` that you made by hand works as before.

## Buildings and land

The same key gives the property number and the land of each home from the cadastre, and its buildings from the building register (BBR). Boligradar uses a fact from there when the listing does not state it, and the page says so. When the two differ, the listing counts, and the page shows both. Owners report the facts in BBR, so they can be old or wrong.

## Earlier sales

OIS shows the earlier sales of a home, and allows only lookups by hand. So the page of a home copies the property number and opens OIS. You copy the page with the sales and paste it, and Boligradar reads the sales from the text. You can also type a sale. The page then compares the asking price with the last normal sale, and with how prices in that part of the country rose. The sales stay on your computer.

## Plans and risks

After each collection, Boligradar asks open services of the authorities about the place of each home that a search wants. It sends the coordinates of the home and the code of its municipality. This needs no key of its own, but it needs the address of the home, so see [the key](#the-key-for-public-registers).

The page of a home shows its local plans, proposals nearby, its preservation value, whether rain or the sea can be a problem, and whether a region has registered contaminated soil on the plot or near it. It also shows the noise from roads, railways and Copenhagen Airport. A search can have a limit or a wish for road noise, for a lake or a stream on the plot or within 100 m, for how much of the plot is protected nature, and for protected nature within 100 m. The lakes and streams come from the detailed public map, protected or not, but small garden ponds are often missing. A model that reads the text and the photos can add those, and the page says so. So a wish hides less than a limit. Outside the largest towns the noise map has only the large roads, so there the road noise is often unknown. A home can also have a warning in the list. "Not checked" never means "no risk".

## Local plans

A local plan has rules about roofs, fences, carports and all-year living that stand only in its document. You can add the file to a home by hand, under "Documents". Boligradar can also fetch it for you.

This is off, because the site with the documents, `dokument.plandata.dk`, refuses programs in its `robots.txt`. Switch it on only when the authority behind Plandata.dk allows it for you. Set this in `settings.toml`, and restart. A new file already has the section, with `enabled = false`: change it there. An older file does not have it: add it.

```toml
[sources."dokument.plandata.dk"]
enabled = true
```

Boligradar then gets the plans of the homes that fit the limits of your searches. It gets one at a time, with 10 to 13 seconds between two, and each plan only once. The line about the collection shows how many are left, and has a button to stop. While the model is on, it reads each plan by itself. `plans_per_day` in `settings.toml` limits that for the fetched ones.
