/**
 * Short introductions shown when a Ramsar Site is selected on the climate
 * monitoring pages. Keyed by official Ramsar Site number (see data/ramsar-sites.json).
 * Photographs live in public/images/sites/<id>/ and also appear in the site gallery.
 */
export type SiteIntro = {
  image: string;
  alt: string;
  /** CSS aspect-ratio for the card photo when the default 3 / 2 crop would cut the subject. */
  aspect?: string;
  /** Photo credit, shown on the card. Keep in step with the site folder's credits.json. */
  credit?: string;
  description: string;
};

export const siteIntros: Record<number, SiteIntro> = {
  1205: {
    image: "/images/sites/1205/01-mangrove-creek.jpg",
    alt: "Aerial view of boats on a winding tidal creek through dense mangrove forest, with birds flying overhead",
    description:
      "Bhitarkanika Mangroves in Kendrapara district, Odisha, is one of the finest remaining mangrove forests on India’s coast, a maze of tidal creeks, rivers and mudflats in the Brahmani–Baitarani delta. It holds 55 of India’s 58 recorded mangrove species and the country’s densest population of saltwater crocodiles, while nearby Gahirmatha beach is among the world’s largest nesting grounds for olive ridley turtles. The forests shield millions of people from cyclones and tidal surges and are a key nursery for estuarine fish.",
  },
  229: {
    image: "/images/sites/229/01-lagoon-channels.jpg",
    alt: "A boat moored beside grassy fishing embankments and channels stretching across Chilika lagoon",
    description:
      "Chilika Lake in Odisha is Asia’s largest brackish-water lagoon, separated from the Bay of Bengal by a long sandy ridge, so its salinity shifts sharply with the seasons. Designated in 1981 as one of India’s first two Ramsar Sites, it is a major wintering ground for migratory waterbirds, holds 118 fish species and the endangered Irrawaddy dolphin, and supports a large fishing community. After silt choked its sea mouth in the 1990s, a new outlet restored the lagoon and won a Ramsar Wetland Conservation Award in 2002.",
  },
  230: {
    image: "/images/sites/230/01-painted-stork-colony.jpg",
    alt: "A nesting colony of painted storks perched on green acacia trees at Keoladeo",
    description:
      "Keoladeo National Park in Bharatpur, Rajasthan, is a mosaic of ten shallow seasonal lagoons, marsh, grassland and scrub, and one of the world’s most celebrated bird reserves. Designated in 1981 as one of India’s first two Ramsar Sites and also a UNESCO World Heritage Site, it hosts huge breeding colonies of storks, herons and cormorants and thousands of wintering ducks and geese from Central Asia and Siberia. It depends on canal water, and since 1990 it has been on the Montreux Record of threatened Ramsar Sites because of water shortages, grazing and invasive grass.",
  },
  462: {
    image: "/images/sites/462/01-reedbeds-aerial.jpg",
    alt: "Aerial view of vast reedbeds, channels and open water where the Beas and Sutlej rivers meet at Harike",
    description:
      "Harike Lake in Punjab is a shallow reservoir created by the Harike Headworks at the confluence of the Beas and Sutlej rivers, and one of northern India’s largest wetlands. Dotted with islands and mostly covered by reedbeds and floating vegetation, it is a major breeding, wintering and staging ground for waterbirds, with over 200,000 ducks and geese recorded during migration. The lake also supports commercial fisheries and helps regulate the flow of water to the canals that irrigate Punjab and Rajasthan.",
  },
  463: {
    image: "/images/sites/463/01-phumdis-aerial.jpg",
    alt: "Aerial view of Loktak Lake’s circular floating phumdi rings and islands, with hills in the haze beyond",
    description:
      "Loktak Lake in Manipur is the largest freshwater lake in Northeast India, famous for its phumdis, floating mats of vegetation and soil, many shaped by fishers into the rings seen here. The largest phumdi forms Keibul Lamjao, the world’s only floating national park and the last home of the endangered sangai deer. The lake is an important wintering ground for ducks and supplies water for drinking, irrigation and hydropower. Since 1993 it has been on the Montreux Record of threatened Ramsar Sites, after the Ithai Barrage, catchment deforestation and pollution degraded it.",
  },
  1160: {
    image: "/images/sites/1160/01-barrage.jpg",
    alt: "The old Kanjli barrage across the Kali Bein, with the water upstream covered in green floating vegetation",
    description:
      "Kanjli in Kapurthala, Punjab, is a 183-hectare wetland created in 1870, when a small barrage across the Kali Bein stream stored water for irrigation. It supports a rich mix of aquatic and marsh plants, fish and birds, and its waters recharge groundwater and irrigate the fertile farmland around it. The Kali Bein is among the most sacred streams in Punjab, associated with Guru Nanak Dev Ji, and the wetland draws visitors for recreation and nature tourism. Water hyacinth, as seen here, along with pollution and overgrazing, are its main threats.",
  },
  1204: {
    image: "/images/sites/1204/01-backwater-canal.jpg",
    alt: "Aerial view of a fishing boat on a narrow backwater channel lined with coconut palms",
    description:
      "Ashtamudi Wetland in Kollam district, Kerala, is the state’s second-largest estuary: a palm-fringed backwater whose eight branching arms (“ashta mudi”) drain into the Arabian Sea. Its mangroves, shallow channels and brackish waters hold nearly 100 fish species, along with shellfish and resident and migratory birds, and sustain thousands of fishing households. Dense settlement, boat traffic and pollution from surrounding industry put growing pressure on the estuary.",
  },
  1207: {
    image: "/images/sites/1207/01-marsh-and-hills.jpg",
    alt: "Reed-fringed open water and green marsh stretching toward forested hills",
    description:
      "Deepor Beel on the south-western edge of Guwahati, Assam, is a permanent freshwater lake in a former channel of the Brahmaputra River, backed by the forested Rani–Garbhanga hills. It is the city’s only major natural stormwater basin and one of Assam’s largest winter gatherings of waterbirds, including the spot-billed pelican, both adjutant storks and Baer’s pochard. Its 50 fish species, water lilies and makhana support nearby villages, and wild Asian elephants visit its shores, but pollution and water hyacinth threaten the lake.",
  },
  1206: {
    image: "/images/sites/1206/01-upper-lake.jpg",
    alt: "Aerial view at sunset of Bhopal’s Upper Lake, its curving lakeside road and the city beyond",
    description:
      "Bhoj Wetland in Bhopal, Madhya Pradesh, is made up of two connected human-made lakes at the heart of the city. The Upper Lake (Bhojtal) was created in the 11th century by an earthen dam across the Kolans River, and the Lower Lake was built about 200 years ago, largely from its seepage. Together they support rich aquatic plant life, native and stocked fish, reptiles and amphibians, and resident and migratory birds, and the Upper Lake remains a major source of Bhopal’s drinking water.",
  },
  1208: {
    image: "/images/sites/1208/01-fishponds-aerial.jpg",
    alt: "Aerial view of wide sewage-fed fishponds (bheris) separated by tree-lined embankments on Kolkata’s eastern fringe",
    description:
      "East Kolkata Wetlands in West Bengal is a 12,500-hectare mosaic of fishponds, farmland and canals on the city’s eastern edge, and one of the world’s largest systems that treat sewage naturally. Over generations, local farmers learned to channel Kolkata’s wastewater through shallow sun-lit ponds (bheris), where it is cleaned while yielding about 10,500 tonnes of fish a year and some 150 tonnes of vegetables a day. The wetlands sustain tens of thousands of livelihoods, buffer the city against floods and spare it the cost of treatment plants.",
  },
  1570: {
    image: "/images/sites/1570/01-wintering-ducks.jpg",
    alt: "Thousands of wintering ducks taking off from open water in front of Hokersar’s reedbeds on a misty day",
    description:
      "Hokera Wetland (Hokersar), about 10 kilometres from Srinagar in Jammu and Kashmir, is a natural perennial marsh in the Jhelum basin and holds the last surviving reedbeds of the Kashmir Valley. Each winter it fills with great flocks of waterfowl from Siberia, Central Asia, China and northern Europe, among some 68 species including great crested grebe, common shelduck, tufted duck and the ferruginous duck. Its reeds and shallows are also spawning and nursery grounds for fish, and they store floodwater, but housing, garbage and tourism are closing in on the wetland.",
  },
  1209: {
    image: "/images/sites/1209/01-pelican-perches.jpg",
    alt: "Spot-billed pelicans resting on rows of nesting platforms over the water at Kolleru, with farmland beyond",
    description:
      "Kolleru Lake in Andhra Pradesh is one of India’s largest natural freshwater lakes, lying between the Godavari and Krishna deltas and fed by seasonal rivers and drains. It acts as a natural flood-balancing reservoir for both deltas and supports fisheries, aquaculture and farming across the region. It is a key breeding site for the declining spot-billed pelican, now helped by rows of artificial nesting platforms, and hosts many other resident and migratory birds. Encroachment by fishponds, pollution and alternate flooding and drying have put it under heavy pressure.",
  },
  1569: {
    image: "/images/sites/1569/01-lake-reflection.jpg",
    alt: "Snow-capped Himalayan peaks reflected in the turquoise water of Chandra Tal",
    description:
      "Chandertal Wetland (Chandra Tal) is a high-altitude lake at 4,337 metres in the upper Chandra valley of Lahaul and Spiti, Himachal Pradesh, near the Kunzum Pass between the Great Himalaya and Pir Panchal ranges. Ringed by alpine meadows and bare slopes, it is a refuge for snow leopard, Himalayan ibex, blue sheep and red fox, and for birds such as snowcock, golden eagle and black-winged stilt, all adapted to cold, thin air and intense sunlight. Grazing, trekking and litter put pressure on its fragile catchment.",
  },
  2078: {
    image: "/images/sites/2078/01-flamingos-at-dawn.jpg",
    alt: "Flamingos wading in golden early-morning light at Nalsarovar, with a boat of birdwatchers behind",
    description:
      "Nalsarovar in Gujarat is a vast, shallow lake left behind by an ancient sea, and the largest natural wetland in the Thar Desert region, with depth and salinity that rise and fall with the rains. It hosts 210 bird species and an average of about 174,000 birds each winter, from flamingos and pelicans to the critically endangered sociable lapwing, while sarus cranes shelter here in summer when other waters dry up. Endangered Indian wild asses use its edges in the dry season, and the lake supplies drinking water, irrigation and fishing for surrounding villages.",
  },
  2407: {
    image: "/images/sites/2407/01-reservoir-bank.jpg",
    alt: "Clear turquoise water of the Nangal reservoir along a bank of green and autumn-coloured trees",
    description:
      "Nangal Wildlife Sanctuary in Rupnagar, Punjab, lies in the Shivalik foothills on a reservoir built on the Sutlej in 1961 as part of the Bhakra-Nangal Project. Its clear water and wooded banks shelter waterbirds and threatened species such as the Indian pangolin, Egyptian vulture and leopard. By regulating the river’s flow, the reservoir reduces flood risk for more than half a million people downstream. The site also has a place in history: India and China formalised the “Five Principles of Peaceful Coexistence” here in 1954.",
  },
  2408: {
    image: "/images/sites/2408/01-bar-headed-geese.jpg",
    alt: "A flock of bar-headed geese standing in the shallows of a sandbar on the Beas River",
    description:
      "Beas Conservation Reserve in Punjab is a 185-kilometre stretch of the Beas River, winding from the Himalayan foothills to the Harike Headworks through islands, sandbars and braided channels. More than 500 bird species and over 90 fish species are recorded here, and it holds India’s only known population of the endangered Indus river dolphin, along with smooth-coated otters, hog deer and mahseer. Critically endangered gharials were reintroduced in 2017, three decades after they vanished from the river.",
  },
  2410: {
    image: "/images/sites/2410/01-greater-flamingos.jpg",
    alt: "A line of greater flamingos wading through shallow water at Nandur Madhameshwar",
    aspect: "16 / 9",
    description:
      "Nandur Madhameshwar in Nashik district, Maharashtra, is a mosaic of lakes, marshes and riverside forest created by a weir at the confluence of the Godavari and Kadwa rivers. Built to ease water shortages in this dry, rain-shadow corner of the Deccan, it has become a biodiversity hotspot with 536 species recorded, from flamingos and other migratory waterbirds to leopards, Indian sandalwood and the critically endangered Indian and white-rumped vultures. It also buffers floods, but water hyacinth, urban growth and water abstraction put it under pressure.",
  },
  2412: {
    image: "/images/sites/2412/01-spot-billed-ducks.jpg",
    alt: "An Indian spot-billed duck spreading its wings above floating vegetation, with another duck beside it",
    description:
      "Nawabganj Bird Sanctuary in Unnao district, Uttar Pradesh, also known as Shaheed Chandra Shekhar Azad Bird Sanctuary, is a shallow marsh about 45 kilometres from Lucknow, fed by monsoon rains and the Sarda Canal. Around 25,000 waterbirds of some 220 species are regularly recorded here, including the endangered Egyptian vulture and Pallas’s fish eagle, the lesser adjutant and the woolly-necked stork. Protection and tree planting have brought back golden jackals and jungle cats, but water hyacinth and timber removal remain threats.",
  },
  2414: {
    image: "/images/sites/2414/01-ruddy-shelducks.jpg",
    alt: "A flock of ruddy shelducks in flight over marshy fields at Keshopur",
    description:
      "Keshopur-Miani Community Reserve in Gurdaspur, Punjab, is a patchwork of natural marshes, fishponds and wet farmland fed by monsoon run-off. Managed with local villagers, its ponds raise fish and crops such as lotus and water chestnut while sheltering 344 plant species and flocks of wintering waterbirds, from ruddy shelducks to the vulnerable common pochard. The endangered spotted pond turtle also lives here. Keshopur is a working example of the Ramsar idea of “wise use”: a wetland that feeds people and supports wildlife at the same time.",
  },
  2436: {
    image: "/images/sites/2436/01-storks-over-marsh.jpg",
    alt: "Asian openbill storks and egrets flying low over a reedy marsh at Kabartal",
    description:
      "Kabartal Wetland, also known as Kanwar Jheel, in Begusarai district, Bihar, is a 2,620-hectare oxbow wetland in the floodplain of the Burhi Gandak, one of 18 linked wetlands in the area. In the monsoon it floods up to 1.5 metres deep, absorbing water in a state where most land is flood-prone, and in the dry season its marshes are farmed. It records 221 bird species, including 58 migrants on the Central Asian Flyway, three critically endangered vultures, the sociable lapwing and Baer’s pochard, as well as over 50 fish species.",
  },
  2437: {
    image: "/images/sites/2437/01-reedbed.jpg",
    alt: "Ducks resting on open water beside a reedbed island, with tall trees on the far bank of Asan reservoir",
    description:
      "Asan Conservation Reserve in Dehradun district is Uttarakhand’s first Ramsar Site: a 444-hectare stretch of the Asan River down to its confluence with the Yamuna. Silt settling behind the Asan Barrage, built in 1967, created shallow reedbeds and open water that now host some 330 bird species, including critically endangered vultures and Baer’s pochard, and large winter flocks of red-crested pochard and ruddy shelduck. Its 49 fish species include the endangered golden mahseer.",
  },
  2441: {
    image: "/images/sites/2441/01-crater-aerial.jpg",
    alt: "Aerial view of Lonar’s green crater lake inside a forested circular crater rim, with old temples along its edge",
    description:
      "Lonar Lake in Buldhana, Maharashtra, fills an almost perfectly circular crater blasted into the Deccan basalt by a meteorite impact. With no outflow, evaporation has made its water highly saline and alkaline, a harsh chemistry where only specialised microbes such as cyanobacteria thrive. Freshwater springs on the forested crater walls support far more life: 160 bird species including the woolly-necked stork and common pochard, 46 reptiles and 12 mammals, among them the grey wolf. Sewage and unregulated tourism threaten this rare geological and ecological site.",
  },
  2459: {
    image: "/images/sites/2459/01-marsh-view.jpg",
    alt: "Shallow pools and scrub-covered marsh stretching across Bhindawas wetland on a clear winter day",
    description:
      "Bhindawas Wildlife Sanctuary in Jhajjar district is Haryana’s largest wetland: a 412-hectare human-made freshwater marsh, protected since 1986. More than 250 bird species rest and roost here through the year, including over ten globally threatened species such as the Egyptian vulture, steppe eagle, Pallas’s fish eagle and black-bellied tern, along with internationally important numbers of greylag geese and Indian cormorants. The wetland also recharges groundwater and buffers the surrounding farmland against floods.",
  },
  2463: {
    image: "/images/sites/2463/01-bar-headed-geese.jpg",
    alt: "Bar-headed geese swimming on blue water at Haiderpur, with a black-winged stilt in the foreground",
    aspect: "16 / 9",
    description:
      "Haiderpur Wetland in Muzaffarnagar, Uttar Pradesh, formed in 1984 when the Madhya Ganga Barrage flooded part of the Ganga floodplain, and lies within Hastinapur Wildlife Sanctuary. It supports over 300 bird species and more than 25,000 waterbirds, including internationally important numbers of bar-headed and greylag geese, plus more than 15 globally threatened species such as the gharial, hog deer, Indian skimmer and golden mahseer. Swamp deer shelter here during seasonal floods, and the wetland supports local livelihoods and helps regulate water flows.",
  },
  2464: {
    image: "/images/sites/2464/01-flamingos.jpg",
    alt: "Large flocks of lesser and greater flamingos wading in shallow water at Khijadia",
    description:
      "Khijadia Wildlife Sanctuary near Jamnagar, Gujarat, is a freshwater wetland on the Gulf of Kutch coast, formed after a bund was built in 1920 to keep seawater off farmland. Fresh water on one side and saline marsh, mudflats and mangroves on the other make it one of north-west India’s richest bird habitats, with over 310 species and more than 165,000 waterbirds counted. It holds internationally important numbers of Dalmatian pelicans, greylag geese and common cranes, along with flamingos, Pallas’s fish eagles and Indian skimmers.",
  },
  2465: {
    image: "/images/sites/2465/01-lake-view.jpg",
    alt: "Green marsh meadows stretching to the open water of Bakhira lake under a clear blue sky",
    description:
      "Bakhira Wildlife Sanctuary in Sant Kabir Nagar, Uttar Pradesh, is the largest natural floodplain wetland in the eastern part of the state, a shallow freshwater marsh fed by monsoon rain and the Ami River. Protected since 1980, it hosts over 80 bird species, including Sarus cranes and more than 25 winter migrants on the Central Asian Flyway, such as the greater spotted eagle and common pochard. Its 45 fish and 119 plant species support local fisheries and groundwater recharge.",
  },
  2471: {
    image: "/images/sites/2471/01-lake-reflections.jpg",
    alt: "Coconut palms and forest reflected in the still water of Nanda Lake, with hills in the distance",
    aspect: "1200 / 522",
    description:
      "Nanda Lake in South Goa, Goa’s first Ramsar Site, is a set of seasonal freshwater marshes beside a tributary of the Zuari River, flooded each year by closing a sluice gate to the river channel. The water it holds through the dry months irrigates rice paddies downstream, supports fishing and recreation, and the marsh shields lower areas from monsoon floods. It draws migratory and resident waterbirds such as black-headed ibis, bronze-winged jacana, intermediate egret and lesser whistling duck. Invasive species, garbage and overfishing threaten it, and it still lacks a management plan.",
  },
  2472: {
    image: "/images/sites/2472/01-coral-island.jpg",
    alt: "Aerial view of a small vegetated coral island with a curving sand spit, surrounded by turquoise reef shallows",
    description:
      "The Gulf of Mannar Marine Biosphere Reserve off Ramanathapuram, Tamil Nadu, was the first marine biosphere reserve in South and South-East Asia: a chain of small coral islands, reefs, seagrass meadows and mangroves where the Bay of Bengal meets the Indian Ocean. It holds 117 coral species, over 450 fish including four seahorses, four sea turtles and 11 mangroves, along with dugongs, whale sharks and humpback dolphins. Marakkayar fishing communities depend on these waters, which face over-harvesting, habitat loss and pollution from the land.",
  },
  2479: {
    image: "/images/sites/2479/01-painted-stork-nests.jpg",
    alt: "Painted storks standing on their stick nests in the top of a thorny tree at Koonthankulam",
    description:
      "Koonthankulam Bird Sanctuary in Tirunelveli, Tamil Nadu, is a group of centuries-old irrigation tanks linked by canals and fed by rivers from the Western Ghats and the monsoon rains. It is one of the largest breeding grounds for waterbirds in South India and an Important Bird Area on the Central Asian Flyway, where painted storks, spot-billed pelicans, oriental darters and herons nest close to village homes, and pintails and wigeons spend the winter. Villagers have protected the birds for generations, and the tanks irrigate local farms and buffer floods.",
  },
  2480: {
    image: "/images/sites/2480/01-pintails-resting.jpg",
    alt: "Rows of wintering ducks, mostly northern pintails, resting on mud bunds between shallow pools at Karikili",
    description:
      "Karikili Bird Sanctuary in Chengalpattu, Tamil Nadu, is made up of two rain-fed irrigation tanks covering about 58 hectares, set among low rocky hillocks and planted with Barringtonia and babul trees. Protected since 1972, it fills in the monsoon and draws resident and migratory waterbirds, with oriental darters and spot-billed pelicans breeding here and wintering ducks resting on its bunds. Local farmers have long protected the birds because their droppings enrich the water that irrigates nearby fields. Rainfall here swings from 400 to almost 1,700 mm a year.",
  },
  2484: {
    image: "/images/sites/2484/01-lake-aerial.jpg",
    alt: "Aerial view of Pala Lake, a deep round lake with marshy edges, surrounded by dense forested hills",
    aspect: "650 / 316",
    credit: "E&F, MADC (10 Feb 2021)",
    description:
      "Pala Wetland, also known as Palak Dil, in Saiha district is the largest natural wetland in Mizoram: a deep lake, averaging over 16 metres, ringed by marsh and forested hills rising to nearly 600 metres. Its forests and marshes hold 222 bird species along with sambar, barking deer, wild pig and endangered hoolock gibbons and Phayre’s leaf monkeys. Revered by the Mara people, the lake supplies fish, drinking water and irrigation for wet rice to nearby villages. Road building, hunting and illegal logging threaten it, and a management plan is now being put in place.",
  },
  2486: {
    image: "/images/sites/2486/01-painted-storks.jpg",
    alt: "Painted storks perched on the green canopy of babul trees at Kanjirankulam",
    aspect: "755 / 348",
    description:
      "Kanjirankulam Bird Sanctuary in Ramanathapuram, Tamil Nadu, is a small irrigation tank ringed by babul trees, where herons and other waterbirds gather each season to nest. Its tree colonies shelter painted storks, spot-billed pelicans, oriental darters and black-headed ibises, and nearby villagers have long protected the birds from poaching. The tank irrigates surrounding farms and helps control floods and erosion, but invasive Prosopis is crowding out the native babul, and erratic rains make its water levels vary sharply from year to year.",
  },
  2487: {
    image: "/images/sites/2487/01-lake-view.jpg",
    alt: "Ansupa Lake seen across flowering bougainvillea, with forested hills on the far shore",
    description:
      "Ansupa Lake in Cuttack district, Odisha, is a freshwater oxbow lake left behind by the meandering Mahanadi River and ringed by forested hills. Though small, it supports some 194 bird species, 61 fish species and 244 aquatic plants, including the endangered Indian skimmer and black-bellied tern. The lake meets local water needs and sustains fishing and farming, but its silted link to the Mahanadi leaves it prone to drying in severe droughts.",
  },
  2595: {
    image: "/images/sites/2595/01-red-wattled-lapwing.jpg",
    alt: "A red-wattled lapwing standing among water lilies and floating plants in a misty marsh",
    description:
      "Jai Prakash Narayan Bird Sanctuary, also known as Surha Tal, near Ballia in Uttar Pradesh, is a freshwater lake left by an old meander of the Ganga and fed by three inflow channels. Surrounded by marshes, floodplains and rice paddies, it stays wet when smaller wetlands nearby dry out, making it a vital summer refuge for waterbirds such as the common pochard and Indian river tern. It also holds 221 plant and 66 fish species, which draw the vulnerable fishing cat to feed, and seasonal fishing controls help protect its stocks.",
  },
  2597: {
    image: "/images/sites/2597/01-bamboo-raft.jpg",
    alt: "A person on a bamboo raft on the still, mirror-like water of Glaw Lake, with forested hills and blue mountains behind",
    description:
      "Glaw Lake in Lohit district, Arunachal Pradesh, is a mountain lake at about 1,200 metres inside Kamlang Tiger Reserve, fed by perennial streams in the Eastern Himalaya biodiversity hotspot. More than 150 tree species and 49 orchids grow in its catchment, and the wider reserve shelters four big cats: tiger, leopard, clouded leopard and snow leopard. The lake is a wintering ground for the critically endangered white-bellied heron and is held sacred by the Mishmi community, who are helping shape its restoration plan.",
  },
  2549: {
    image: "/images/sites/2549/01-storks-and-pelicans.jpg",
    alt: "Painted storks, spot-billed pelicans and egrets feeding in the shallow water of Nanjarayan lake",
    description:
      "Nanjarayan Bird Sanctuary near Tiruppur, Tamil Nadu, is a freshwater lake built about 400 years ago by King Nanjarayan, after whom it is named. Fed by rain, catchment run-off and the Nallar River, it irrigates nearby farms, and babul trees on its bunds give nesting space to Indian darters and Indian cormorants. In all it hosts 191 bird species, from painted storks and pelicans to egrets, along with 87 butterflies, 21 reptiles and breeding Indian flapshell turtles. Declared a bird sanctuary in 2022, it is managed by the forest department together with local community groups.",
  },
  2560: {
    image: "/images/sites/2560/01-sacred-lake.jpg",
    alt: "Khecheopalri Lake ringed by dense temperate forest, with prayer flags along its grassy shore",
    description:
      "Khecheopalri Wetland in West Sikkim is a sacred lake at around 1,700 metres, cradled by peatland and temperate forest of evergreen oak, chestnut and laurel. Revered by Buddhist and Hindu communities and lined with prayer flags, it is one of Sikkim’s best-known pilgrimage sites. More than 680 species find refuge here, including the endangered red panda and Himalayan black bear, and the lake is a stopover for birds crossing the Himalayas, among them the critically endangered Baer’s pochard. High-altitude temperate wetlands like this are rare in India.",
  },
  2567: {
    image: "/images/sites/2567/01-flamingos-and-pelican.jpg",
    alt: "Greater flamingos feeding beside cormorants and a pelican in still water at Menar",
    description:
      "Menar Wetland Complex near Udaipur, Rajasthan, links three village ponds, Braham, Dhand and Kheroda talab, through farmland that floods each monsoon. The seasonal wetland draws about 110 waterbird species, 67 of them migrants, from flamingos and pelicans to cormorants and ducks, and also hosts critically endangered white-rumped and long-billed vultures. Old mango trees around Braham talab shelter a large colony of Indian flying foxes. Menar is known as the “bird village”: its residents ban poaching and fishing, making it one of Rajasthan’s best examples of community-led conservation.",
  },
  2568: {
    image: "/images/sites/2568/01-demoiselle-cranes.jpg",
    alt: "Demoiselle cranes drinking at a desert pond at Khichan, with sandy, rocky ground behind",
    aspect: "16 / 9",
    description:
      "Khichan Wetland near Phalodi, Rajasthan, is a small desert wetland in the northern Thar made up of the Ratri nadi and the Vijaysagar talab, with surrounding scrub and riverside habitat. Every winter more than 22,000 demoiselle cranes arrive from Central Asia, one of the largest gatherings of the species anywhere, alongside some 150 other bird species. The villagers of Khichan have long fed and protected the cranes, and today work to reduce deaths from power-line collisions and stray dogs, making the site a celebrated example of community-led conservation.",
  },
  2576: {
    image: "/images/sites/2576/01-egrets-in-flight.jpg",
    alt: "A flock of egrets flying low over still water in front of dense green woodland",
    description:
      "Gokul Jalashay in Buxar district, Bihar, is a 448-hectare oxbow lake on the southern bank of the Ganga, shaped each year by the river’s flood pulse. After the monsoon it swells and shields nearby villages from floods; in the dry months its edges give way to marsh and farmland that feed and shelter more than 50 bird species. Villagers depend on it for fishing, farming and irrigation, and every year, during a traditional festival, they come together to clear weeds and clean its catchment.",
  },
  2579: {
    image: "/images/sites/2579/01-red-crested-pochards.jpg",
    alt: "A raft of red-crested pochards and other wintering ducks on open water in front of a reedbed",
    aspect: "1017 / 380",
    description:
      "Gogabil Lake in Katihar district, Bihar, is an oxbow lake lying between the Ganga and Mahananda rivers; in high floods it links the two. It is Bihar’s first Community Reserve, protected and managed by local villagers, and an Important Bird Area where ducks such as the red-crested and common pochard winter on the Central Asian Flyway. The vulnerable wallago catfish breeds here, and the lake supports fishing, cattle grazing and irrigation, though fertiliser and pesticide run-off from surrounding farms threatens its waters.",
  },
  2536: {
    image: "/images/sites/2536/01-bar-headed-geese.jpg",
    alt: "A close group of bar-headed geese swimming on choppy water at Magadi Kere",
    aspect: "16 / 9",
    description:
      "Magadi Kere Conservation Reserve in Gadag district, Karnataka, is a village tank built to store monsoon rain for irrigation. Over time its water turned too alkaline for crops, but it became a haven for birds instead: more than 165 species and around 30,000 waterbirds have been recorded, and it is one of the largest wintering grounds for bar-headed geese in southern India. Northern shovelers, garganeys and common pochards also winter here, and the endangered Indian pangolin has been seen nearby. Villagers still use the tank for grazing cattle and fishing.",
  },
  2537: {
    image: "/images/sites/2537/01-egrets-on-bund.jpg",
    alt: "A row of egrets and black-headed ibises resting on the lake bund at Karaivetti, with a wooded island behind",
    description:
      "Karaivetti Bird Sanctuary in Ariyalur district is one of the largest inland freshwater lakes in Tamil Nadu and a key stopover on the Central Asian Flyway. Some 10,000 birds of 14 colonial species nest in its babul trees, and as the water recedes after January, painted storks and other large waterbirds gather in some of the biggest numbers recorded at any lake in the state. It also shelters greater spotted and tawny eagles and Indian flap-shelled turtles. Topped up from the Mettur Dam in the dry months, the lake irrigates about 4,000 hectares of farmland.",
  },
  2538: {
    image: "/images/sites/2538/01-shola-marsh.jpg",
    alt: "A grassy freshwater marsh clearing ringed by dense shola forest at Longwood near Kotagiri",
    description:
      "Longwood Shola Reserve Forest near Kotagiri in the Nilgiri Hills, Tamil Nadu, protects seasonal freshwater marshes and streams set within a shola, the patchy montane evergreen forest unique to the high Western Ghats. It is the last natural shola left around Kotagiri and is rich in endemics: about 40 trees, 14 frogs, 14 birds and four reptiles found only in the Western Ghats. It is a stronghold for the endangered black-chinned Nilgiri laughingthrush, the Nilgiri blue robin and the Nilgiri wood pigeon. A local residents’ committee works with forest officials to guard it against encroachment and invasive plants.",
  },
  2545: {
    image: "/images/sites/2545/01-bar-headed-geese.jpg",
    alt: "Bar-headed geese resting on a grassy bank and flying over the water at Nagi reservoir",
    description:
      "Nagi Bird Sanctuary in Jamui district, Bihar, is a clear-water reservoir formed by damming the Nagi River, set among hills covered in dry deciduous forest. Protected since 1984 and listed as an Important Bird Area, it hosts one of the largest gatherings of bar-headed geese on the Indo-Gangetic plain, along with wintering Baer’s pochards and steppe eagles among more than 75 bird species. Its waters, home to 33 fish species, also irrigate over 9,800 acres of farmland and draw visitors for recreation and nature education.",
  },
  2546: {
    image: "/images/sites/2546/01-pelicans.jpg",
    alt: "Great white pelicans gathered on a small mound in the water on a misty winter morning",
    description:
      "Nakti Bird Sanctuary in Jamui district, Bihar, is a reservoir created by the Nakti Dam for irrigation, set in hills covered in dry deciduous forest, close to its twin, Nagi. Protected since 1984, it becomes a major wintering ground each year, when more than 20,000 birds gather here, including one of the largest congregations of red-crested pochards on the Indo-Gangetic plain. More than 150 species of birds, mammals, fish, reptiles and plants live here, among them wild Asian elephants. The reservoir supplies water to local farms and homes and is popular with birdwatchers.",
  },
  2548: {
    image: "/images/sites/2548/01-salt-marsh-aerial.jpg",
    alt: "Aerial view of Kazhuveli’s shallow brackish marsh with grassy islands and scattered egrets under a cloudy sky",
    description:
      "Kazhuveli Bird Sanctuary in Viluppuram, Tamil Nadu, is the second-largest brackish lake in peninsular India, linked to the Bay of Bengal through the Uppukalli creek. Tides and cyclones push seawater in from the north, so the lake grades from salty to fresh, creating a migration path and spawning ground for 85 fish species. Over 2,000 colonial birds, especially spot-billed pelicans, nest in its trees each season, and migrants such as greater spotted and imperial eagles feed here. In all, it supports 229 bird species, plus flap-shelled turtles and star tortoises.",
  },
  2583: {
    image: "/images/sites/2583/01-ducks-in-flight.jpg",
    alt: "A huge flock of wintering ducks taking flight over the blue water of Kopra reservoir",
    description:
      "Kopra Jalashay in Bilaspur, Chhattisgarh, is an irrigation reservoir in the upper Mahanadi catchment, surrounded by farmland and villages, and the state’s first Ramsar Site. Its open water and shallow, nutrient-rich backwaters draw more than 60 migratory bird species to feed, nest and rest, including great flocks of wintering ducks, the greater spotted eagle and the endangered Egyptian vulture. Popular with local people and birdwatchers, it faces siltation, invasive species and intensive farming in its catchment, and a management plan has yet to be prepared.",
  },
  2588: {
    image: "/images/sites/2588/01-flamingos.jpg",
    alt: "A large flock of flamingos feeding in shallow water at dusk, with a few birds in flight",
    description:
      "Chhari Dhand in Kachchh district, Gujarat, is a seasonal saline wetland lying between the Banni grasslands and the salt flats of the Rann of Kutch. Monsoon floods turn it into wide, shallow lakes that draw flamingos, pelicans, storks and some 30,000 wintering common cranes each year, along with the critically endangered sociable lapwing. Chinkara, wolves and desert foxes roam its edges, and drought-adapted plants such as the critically endangered guggul tree grow nearby. Restoration work now targets the invasive species that threaten it.",
  },
  2491: {
    image: "/images/sites/2491/01-egret-and-heron.jpg",
    alt: "A great egret and a grey heron wading through floating vegetation at Chitrangudi",
    aspect: "752 / 338",
    description:
      "Chitrangudi Bird Sanctuary in Ramanathapuram district, Tamil Nadu, is a rain-fed irrigation tank known locally as Chitrangudi Kanmoli, next to Kanjirankulam Bird Sanctuary. Protected since 1989 and listed as an Important Bird Area, it is a breeding ground for spot-billed pelicans, painted storks, egrets and grey herons among some 50 bird species. Fed only by rain and run-off, it can dry out in summer, but it also soaks up heavy rains, traps sediment and recharges groundwater for the surrounding farmland.",
  },
  2494: {
    image: "/images/sites/2494/01-dam-spillway.jpg",
    alt: "Hirakud Dam with its spillway gates open, the vast reservoir on one side and the Mahanadi floodplain on the other",
    description:
      "Hirakud Reservoir in Odisha is one of India’s largest human-made lakes, held back by nearly 26 kilometres of earthen and concrete dams across the Mahanadi River. It moderates floods in the Mahanadi Delta, irrigates around 436,000 hectares, and generates about 350 megawatts of hydropower. The reservoir is also home to more than 130 bird species and some 54 fish species, whose catch of around 480 tonnes a year supports more than 7,000 fishing families.",
  },
  2496: {
    image: "/images/sites/2496/01-reed-channel.jpg",
    alt: "A still channel reflecting white clouds, flanked by dry winter reedbeds at Hygam",
    aspect: "16 / 9",
    description:
      "Hygam Wetland Conservation Reserve in Baramulla, Jammu and Kashmir, is a floodplain marsh in the Jhelum basin, linked to Wular Lake, India’s largest freshwater lake. Lying on the Central Asian Flyway, it draws more than 40,000 resident and migratory birds each year, and shelters Eurasian otters and fish such as common carp. The wetland soaks up floodwater, recharges aquifers, helps regulate Wular’s water level and supplies fish and wood to nearby villages, but siltation, willow plantations and nutrient build-up are steadily shrinking it.",
  },
  2534: {
    image: "/images/sites/2534/01-estuary-mouth.jpg",
    alt: "Sand spit and forested headland where the Aghanashini River meets the Arabian Sea under monsoon clouds",
    description:
      "Aghanashini Estuary in Uttara Kannada, Karnataka, is where the free-flowing Aghanashini River meets the Arabian Sea. Its mangroves, intertidal mudflats and shallow brackish waters support more than 80 fish species and around 55,000 waterbirds, and sustain over 6,000 households through fishing, bivalve harvesting, salt production and the salt-tolerant “kagga” rice. The estuary also buffers the coast against floods and erosion.",
  },
  2535: {
    image: "/images/sites/2535/01-waterbirds.jpg",
    alt: "Painted storks and Eurasian spoonbills feeding in the shallow waters of Ankasamudra tank",
    description:
      "Ankasamudra Bird Conservation Reserve in Vijayanagara district, Karnataka, is a centuries-old village irrigation tank that has become a freshwater refuge for resident and migratory birds. Its shallow waters, mudbanks and submerged trees support large breeding colonies of painted storks and spoonbills, along with pelicans, herons, cormorants and ibises, making this small wetland important for bird conservation in the dry Deccan landscape.",
  },
};
