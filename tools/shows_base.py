# Base list of shows: act, origin, tour, date, city, venue.
# Sources: austadiums.com artist + crowds pages, setlist.fm, Rolling Stone AU, themusic.com.au, noise11 (Dec 2026).
# Each tour: (tour_id, act, origin, tour_name, source, [(date, city, venue), ...])
TOURS = [
 ("rhcp-2023","Red Hot Chili Peppers","International","Global Stadium Tour 2023","austadiums",[
  ("2023-01-29","Brisbane","Suncorp Stadium"),("2023-02-02","Sydney","Accor Stadium"),("2023-02-04","Sydney","Accor Stadium"),
  ("2023-02-07","Melbourne","Marvel Stadium"),("2023-02-09","Melbourne","Marvel Stadium"),("2023-02-12","Perth","Optus Stadium")]),
 ("elton-2023","Elton John","International","Farewell Yellow Brick Road","austadiums",[
  ("2023-01-08","Newcastle","McDonald Jones Stadium"),("2023-01-10","Newcastle","McDonald Jones Stadium"),
  ("2023-01-13","Melbourne","AAMI Park"),("2023-01-14","Melbourne","AAMI Park"),
  ("2023-01-17","Sydney","Allianz Stadium"),("2023-01-18","Sydney","Allianz Stadium"),("2023-01-21","Brisbane","Suncorp Stadium")]),
 ("sheeran-2023","Ed Sheeran","International","+-=÷x (Mathematics) Tour","austadiums",[
  ("2023-02-17","Brisbane","Suncorp Stadium"),("2023-02-18","Brisbane","Suncorp Stadium"),("2023-02-19","Brisbane","Suncorp Stadium"),
  ("2023-02-24","Sydney","Accor Stadium"),("2023-02-25","Sydney","Accor Stadium"),
  ("2023-03-02","Melbourne","MCG"),("2023-03-03","Melbourne","MCG"),("2023-03-07","Adelaide","Adelaide Oval"),("2023-03-12","Perth","Optus Stadium")]),
 ("styles-2023","Harry Styles","International","Love On Tour","austadiums",[
  ("2023-02-20","Perth","HBF Park"),("2023-02-24","Melbourne","Marvel Stadium"),("2023-02-25","Melbourne","Marvel Stadium"),
  ("2023-02-28","Gold Coast","People First Stadium"),("2023-03-03","Sydney","Accor Stadium"),("2023-03-04","Sydney","Accor Stadium")]),
 ("mccartney-2023","Paul McCartney","International","Got Back","austadiums",[
  ("2023-10-18","Adelaide","Adelaide Entertainment Centre"),("2023-10-21","Melbourne","Marvel Stadium"),("2023-10-24","Newcastle","McDonald Jones Stadium"),
  ("2023-10-27","Sydney","Allianz Stadium"),("2023-11-01","Brisbane","Suncorp Stadium"),("2023-11-04","Gold Coast","People First Stadium")]),
 ("defleppard-2023","Def Leppard & Mötley Crüe","International","The World Tour","austadiums",[
  ("2023-11-08","Brisbane","Suncorp Stadium"),("2023-11-11","Sydney","Engie Stadium"),("2023-11-14","Melbourne","Marvel Stadium")]),
 ("robbie-2023","Robbie Williams","International","XXV Tour","austadiums",[
  ("2023-11-16","Sydney","Allianz Stadium"),("2023-11-22","Melbourne","AAMI Park"),("2023-11-23","Melbourne","AAMI Park")]),
 ("coldplay-2023","Coldplay","International","Music of the Spheres","austadiums + setlist.fm",[
  ("2023-11-18","Perth","Optus Stadium"),("2023-11-19","Perth","Optus Stadium")]),
 ("foo-2023","Foo Fighters","International","Everything or Nothing at All","austadiums",[
  ("2023-11-29","Perth","HBF Park"),("2023-12-02","Adelaide","Coopers Stadium"),("2023-12-04","Melbourne","AAMI Park"),
  ("2023-12-06","Melbourne","AAMI Park"),("2023-12-09","Sydney","Accor Stadium"),("2023-12-12","Brisbane","Suncorp Stadium")]),
 ("blink-2024","Blink-182","International","One More Time... Tour","Rolling Stone AU",[
  ("2024-02-08","Perth","RAC Arena"),("2024-02-09","Perth","RAC Arena"),("2024-02-11","Adelaide","Adelaide Entertainment Centre"),
  ("2024-02-13","Melbourne","Rod Laver Arena"),("2024-02-14","Melbourne","Rod Laver Arena"),("2024-02-16","Sydney","Qudos Bank Arena"),
  ("2024-02-17","Sydney","Qudos Bank Arena"),("2024-02-19","Brisbane","Brisbane Entertainment Centre"),("2024-02-20","Brisbane","Brisbane Entertainment Centre"),
  ("2024-02-21","Brisbane","Brisbane Entertainment Centre"),("2024-02-23","Sydney","Qudos Bank Arena"),("2024-02-24","Sydney","Qudos Bank Arena"),
  ("2024-02-26","Melbourne","Rod Laver Arena"),("2024-02-27","Melbourne","Rod Laver Arena"),("2024-02-29","Melbourne","Rod Laver Arena")]),
 ("pink-2024","P!nk","International","Summer Carnival","austadiums",[
  ("2024-02-09","Sydney","Allianz Stadium"),("2024-02-10","Sydney","Allianz Stadium"),("2024-02-13","Newcastle","McDonald Jones Stadium"),
  ("2024-02-16","Brisbane","Suncorp Stadium"),("2024-02-17","Brisbane","Suncorp Stadium"),("2024-02-20","Gold Coast","People First Stadium"),
  ("2024-02-23","Melbourne","Marvel Stadium"),("2024-02-24","Melbourne","Marvel Stadium"),("2024-02-27","Adelaide","Adelaide Oval"),
  ("2024-03-01","Perth","Optus Stadium"),("2024-03-02","Perth","Optus Stadium"),("2024-03-12","Melbourne","Marvel Stadium"),
  ("2024-03-13","Melbourne","Marvel Stadium"),("2024-03-16","Sydney","Accor Stadium"),("2024-03-19","Brisbane","Suncorp Stadium"),
  ("2024-03-22","Townsville","Queensland Country Bank Stadium"),("2024-03-23","Townsville","Queensland Country Bank Stadium")]),
 ("swift-2024","Taylor Swift","International","The Eras Tour","austadiums",[
  ("2024-02-16","Melbourne","MCG"),("2024-02-17","Melbourne","MCG"),("2024-02-18","Melbourne","MCG"),
  ("2024-02-23","Sydney","Accor Stadium"),("2024-02-24","Sydney","Accor Stadium"),("2024-02-25","Sydney","Accor Stadium"),("2024-02-26","Sydney","Accor Stadium")]),
 ("weeknd-2024","The Weeknd","International","After Hours til Dawn","austadiums",[
  ("2024-10-05","Melbourne","Marvel Stadium"),("2024-10-06","Melbourne","Marvel Stadium"),("2024-10-22","Sydney","Accor Stadium"),("2024-10-23","Sydney","Accor Stadium")]),
 ("travis-2024","Travis Scott","International","Circus Maximus","austadiums",[
  ("2024-10-17","Sydney","Allianz Stadium"),("2024-10-18","Sydney","Allianz Stadium"),("2024-10-22","Melbourne","Marvel Stadium"),
  ("2024-10-23","Melbourne","Marvel Stadium"),("2024-10-26","Brisbane","Suncorp Stadium")]),
 ("coldplay-2024","Coldplay","International","Music of the Spheres","austadiums",[
  ("2024-10-30","Melbourne","Marvel Stadium"),("2024-10-31","Melbourne","Marvel Stadium"),("2024-11-02","Melbourne","Marvel Stadium"),("2024-11-03","Melbourne","Marvel Stadium"),
  ("2024-11-06","Sydney","Accor Stadium"),("2024-11-07","Sydney","Accor Stadium"),("2024-11-09","Sydney","Accor Stadium"),("2024-11-10","Sydney","Accor Stadium")]),
 ("pearljam-2024","Pearl Jam","International","Dark Matter World Tour","austadiums",[
  ("2024-11-13","Gold Coast","People First Stadium"),("2024-11-16","Melbourne","Marvel Stadium"),("2024-11-18","Melbourne","Marvel Stadium"),
  ("2024-11-21","Sydney","Engie Stadium"),("2024-11-23","Sydney","Engie Stadium")]),
 ("coldchisel-2024","Cold Chisel","Australian","The Big Five-0 (only the filmed Melbourne show listed)","Wikipedia",[
  ("2024-11-23","Melbourne","Sidney Myer Music Bowl")]),
 ("combs-2025","Luke Combs","International","Growin' Up and Gettin' Old","austadiums",[
  ("2025-01-24","Brisbane","Suncorp Stadium"),("2025-01-25","Brisbane","Suncorp Stadium"),("2025-01-31","Sydney","Accor Stadium"),
  ("2025-02-01","Sydney","Accor Stadium"),("2025-02-07","Melbourne","Marvel Stadium"),("2025-02-08","Melbourne","Marvel Stadium")]),
 ("drake-2025","Drake","International","Anita Max Win Tour","austadiums",[
  ("2025-02-04","Perth","RAC Arena"),("2025-02-05","Perth","RAC Arena"),("2025-02-09","Melbourne","Rod Laver Arena"),("2025-02-10","Melbourne","Rod Laver Arena"),
  ("2025-02-12","Melbourne","Rod Laver Arena"),("2025-02-13","Melbourne","Rod Laver Arena"),("2025-02-16","Sydney","Qudos Bank Arena"),("2025-02-17","Sydney","Qudos Bank Arena"),
  ("2025-02-19","Sydney","Qudos Bank Arena"),("2025-02-20","Sydney","Qudos Bank Arena"),("2025-02-24","Brisbane","Brisbane Entertainment Centre"),("2025-02-25","Brisbane","Brisbane Entertainment Centre")]),
 ("kylie-2025","Kylie Minogue","Australian","Tension Tour","austadiums",[
  ("2025-02-15","Perth","RAC Arena"),("2025-02-18","Adelaide","Adelaide Entertainment Centre"),("2025-02-20","Melbourne","Rod Laver Arena"),
  ("2025-02-21","Melbourne","Rod Laver Arena"),("2025-02-22","Melbourne","Rod Laver Arena"),("2025-02-26","Brisbane","Brisbane Entertainment Centre"),
  ("2025-02-27","Brisbane","Brisbane Entertainment Centre"),("2025-03-01","Sydney","Qudos Bank Arena"),("2025-03-02","Sydney","Qudos Bank Arena"),("2025-03-03","Sydney","Qudos Bank Arena")]),
 ("billie-2025","Billie Eilish","International","Hit Me Hard and Soft Tour","austadiums",[
  ("2025-02-18","Brisbane","Brisbane Entertainment Centre"),("2025-02-19","Brisbane","Brisbane Entertainment Centre"),("2025-02-21","Brisbane","Brisbane Entertainment Centre"),
  ("2025-02-22","Brisbane","Brisbane Entertainment Centre"),("2025-02-24","Sydney","Qudos Bank Arena"),("2025-02-25","Sydney","Qudos Bank Arena"),
  ("2025-02-27","Sydney","Qudos Bank Arena"),("2025-02-28","Sydney","Qudos Bank Arena"),("2025-03-04","Melbourne","Rod Laver Arena"),
  ("2025-03-05","Melbourne","Rod Laver Arena"),("2025-03-07","Melbourne","Rod Laver Arena"),("2025-03-08","Melbourne","Rod Laver Arena")]),
 ("greenday-2025","Green Day","International","The Saviors Tour","austadiums + setlist.fm",[
  ("2025-03-01","Melbourne","Marvel Stadium"),("2025-03-03","Sydney","Engie Stadium")]),
 ("dualipa-2025","Dua Lipa","International","Radical Optimism Tour","austadiums",[
  ("2025-03-17","Melbourne","Rod Laver Arena"),("2025-03-19","Melbourne","Rod Laver Arena"),("2025-03-20","Melbourne","Rod Laver Arena"),
  ("2025-03-22","Melbourne","Rod Laver Arena"),("2025-03-23","Melbourne","Rod Laver Arena"),("2025-03-26","Sydney","Qudos Bank Arena"),
  ("2025-03-28","Sydney","Qudos Bank Arena"),("2025-03-29","Sydney","Qudos Bank Arena")]),
 ("offspring-2025","The Offspring","International","Supercharged Worldwide","austadiums",[
  ("2025-05-04","Adelaide","Adelaide Entertainment Centre"),("2025-05-07","Melbourne","Rod Laver Arena"),("2025-05-08","Melbourne","Rod Laver Arena"),
  ("2025-05-11","Sydney","Qudos Bank Arena"),("2025-05-14","Brisbane","Brisbane Entertainment Centre"),("2025-05-15","Brisbane","Brisbane Entertainment Centre")]),
 ("katy-2025","Katy Perry","International","The Lifetimes Tour","austadiums",[
  ("2025-06-04","Sydney","Qudos Bank Arena"),("2025-06-07","Melbourne","Rod Laver Arena"),("2025-06-09","Sydney","Qudos Bank Arena"),("2025-06-10","Sydney","Qudos Bank Arena"),
  ("2025-06-12","Melbourne","Rod Laver Arena"),("2025-06-13","Melbourne","Rod Laver Arena"),("2025-06-14","Melbourne","Rod Laver Arena"),
  ("2025-06-17","Brisbane","Brisbane Entertainment Centre"),("2025-06-18","Brisbane","Brisbane Entertainment Centre"),("2025-06-22","Perth","RAC Arena"),
  ("2025-06-23","Perth","RAC Arena"),("2025-06-26","Adelaide","Adelaide Entertainment Centre"),("2025-06-27","Adelaide","Adelaide Entertainment Centre"),
  ("2025-06-29","Adelaide","Adelaide Entertainment Centre"),("2025-06-30","Adelaide","Adelaide Entertainment Centre")]),
 ("tyler-2025","Tyler, The Creator","International","Chromakopia: The World Tour","austadiums",[
  ("2025-08-20","Melbourne","Rod Laver Arena"),("2025-08-22","Melbourne","Rod Laver Arena"),("2025-08-23","Melbourne","Rod Laver Arena"),("2025-08-24","Melbourne","Rod Laver Arena"),
  ("2025-08-26","Sydney","Qudos Bank Arena"),("2025-08-27","Sydney","Qudos Bank Arena"),("2025-08-28","Sydney","Qudos Bank Arena"),
  ("2025-08-30","Brisbane","Brisbane Entertainment Centre"),("2025-08-31","Brisbane","Brisbane Entertainment Centre"),("2025-09-04","Perth","RAC Arena"),("2025-09-05","Perth","RAC Arena")]),
 ("paulkelly-2025","Paul Kelly","Australian","2025 arena tour","austadiums",[
  ("2025-08-26","Perth","RAC Arena"),("2025-08-29","Brisbane","Brisbane Entertainment Centre"),("2025-08-30","Sydney","Qudos Bank Arena"),
  ("2025-09-02","Hobart","MyState Bank Arena"),("2025-09-04","Adelaide","Adelaide Entertainment Centre"),("2025-09-06","Melbourne","Rod Laver Arena"),("2025-09-07","Melbourne","Rod Laver Arena")]),
 ("oasis-2025","Oasis","International","Live '25","austadiums",[
  ("2025-10-31","Melbourne","Marvel Stadium"),("2025-11-01","Melbourne","Marvel Stadium"),("2025-11-04","Melbourne","Marvel Stadium"),
  ("2025-11-07","Sydney","Accor Stadium"),("2025-11-08","Sydney","Accor Stadium")]),
 ("metallica-2025","Metallica","International","M72 World Tour","austadiums",[
  ("2025-11-01","Perth","Optus Stadium"),("2025-11-05","Adelaide","Adelaide Oval"),("2025-11-08","Melbourne","Marvel Stadium"),
  ("2025-11-12","Brisbane","Suncorp Stadium"),("2025-11-15","Sydney","Accor Stadium")]),
 ("rufus-2025","RÜFÜS DU SOL","Australian","Inhale / Exhale tour","austadiums",[
  ("2025-11-07","Perth","RAC Arena"),("2025-11-08","Perth","RAC Arena"),("2025-11-11","Adelaide","Adelaide Entertainment Centre"),
  ("2025-11-14","Melbourne","Rod Laver Arena"),("2025-11-15","Melbourne","Rod Laver Arena"),("2025-11-20","Sydney","Qudos Bank Arena"),
  ("2025-11-21","Sydney","Qudos Bank Arena"),("2025-11-22","Sydney","Qudos Bank Arena"),("2025-11-25","Brisbane","Brisbane Entertainment Centre"),("2025-11-26","Brisbane","Brisbane Entertainment Centre")]),
 ("acdc-2025","AC/DC","Australian","Power Up Tour","austadiums",[
  ("2025-11-12","Melbourne","MCG"),("2025-11-16","Melbourne","MCG"),("2025-11-21","Sydney","Accor Stadium"),("2025-11-25","Sydney","Accor Stadium"),
  ("2025-11-30","Adelaide","Adelaide Parklands Street Circuit"),("2025-12-04","Perth","Optus Stadium"),("2025-12-08","Perth","Optus Stadium"),
  ("2025-12-14","Brisbane","Suncorp Stadium"),("2025-12-18","Brisbane","Suncorp Stadium")]),
 ("doja-2025","Doja Cat","International","Ma Vie World Tour","austadiums",[
  ("2025-11-22","Perth","RAC Arena"),("2025-11-25","Melbourne","Rod Laver Arena"),("2025-11-29","Brisbane","Brisbane Entertainment Centre"),
  ("2025-12-01","Sydney","Qudos Bank Arena"),("2025-12-02","Sydney","Qudos Bank Arena")]),
 ("kendrick-2025","Kendrick Lamar","International","Grand National Tour","austadiums",[
  ("2025-12-03","Melbourne","AAMI Park"),("2025-12-04","Melbourne","AAMI Park"),("2025-12-10","Sydney","Allianz Stadium"),("2025-12-11","Sydney","Allianz Stadium")]),
 ("gaga-2025","Lady Gaga","International","The Mayhem Ball","austadiums",[
  ("2025-12-05","Melbourne","Marvel Stadium"),("2025-12-06","Melbourne","Marvel Stadium"),("2025-12-09","Brisbane","Suncorp Stadium"),
  ("2025-12-12","Sydney","Accor Stadium"),("2025-12-13","Sydney","Accor Stadium")]),
 ("domdolla","Dom Dolla","Australian","Stadium shows","austadiums",[
  ("2025-12-20","Sydney","Allianz Stadium"),("2026-09-24","Melbourne","Marvel Stadium")]),
 ("foo-launceston-2026","Foo Fighters","International","Launceston one-off (pilot)","austadiums + setlist.fm",[
  ("2026-01-24","Launceston","UTAS Stadium")]),
 ("sheeran-2026","Ed Sheeran","International","Loop Tour","austadiums",[
  ("2026-01-31","Perth","Optus Stadium"),("2026-02-01","Perth","Optus Stadium"),("2026-02-13","Sydney","Accor Stadium"),("2026-02-14","Sydney","Accor Stadium"),
  ("2026-02-15","Sydney","Accor Stadium"),("2026-02-20","Brisbane","Suncorp Stadium"),("2026-02-21","Brisbane","Suncorp Stadium"),("2026-02-22","Brisbane","Suncorp Stadium"),
  ("2026-02-26","Melbourne","Marvel Stadium"),("2026-02-27","Melbourne","Marvel Stadium"),("2026-02-28","Melbourne","Marvel Stadium"),("2026-03-05","Adelaide","Adelaide Oval")]),
 ("hilltop-2026","Hilltop Hoods","Australian","2026 arena tour","austadiums",[
  ("2026-02-14","Hobart","MyState Bank Arena"),("2026-02-20","Adelaide","Adelaide Entertainment Centre"),("2026-02-21","Adelaide","Adelaide Entertainment Centre"),
  ("2026-02-27","Sydney","Qudos Bank Arena"),("2026-02-28","Sydney","Qudos Bank Arena"),("2026-03-06","Melbourne","Rod Laver Arena"),
  ("2026-03-07","Melbourne","Rod Laver Arena"),("2026-03-14","Brisbane","Brisbane Entertainment Centre"),("2026-03-21","Perth","RAC Arena")]),
 ("lorde-2026","Lorde","International","Ultrasound World Tour","austadiums",[
  ("2026-02-16","Brisbane","Brisbane Entertainment Centre"),("2026-02-18","Sydney","Qudos Bank Arena"),("2026-02-21","Melbourne","Rod Laver Arena"),("2026-02-25","Perth","RAC Arena")]),
 ("badbunny-2026","Bad Bunny","International","Debí Tirar Más Fotos World Tour","austadiums",[
  ("2026-02-28","Sydney","Engie Stadium"),("2026-03-01","Sydney","Engie Stadium")]),
 ("linkin-2026","Linkin Park","International","From Zero World Tour","austadiums",[
  ("2026-03-03","Brisbane","Brisbane Entertainment Centre"),("2026-03-08","Melbourne","Rod Laver Arena"),("2026-03-14","Sydney","Qudos Bank Arena")]),
 ("splitenz-2026","Split Enz","Australian","2026 reunion tour","austadiums",[
  ("2026-05-13","Melbourne","Rod Laver Arena"),("2026-05-18","Sydney","Sydney Entertainment Centre (TikTok)"),("2026-05-22","Perth","RAC Arena"),("2026-05-25","Adelaide","Adelaide Entertainment Centre")]),
 ("massive-2026","Massive Attack","International","2026 Australian tour","austadiums",[
  ("2026-08-06","Brisbane","Brisbane Entertainment Centre"),("2026-08-09","Sydney","Qudos Bank Arena"),("2026-08-11","Melbourne","Rod Laver Arena")]),
 ("tame-2026","Tame Impala","Australian","Deadbeat Tour","themusic.com.au",[
  ("2026-10-09","Brisbane","Brisbane Entertainment Centre"),("2026-10-10","Brisbane","Brisbane Entertainment Centre"),("2026-10-11","Brisbane","Brisbane Entertainment Centre"),
  ("2026-10-14","Melbourne","Rod Laver Arena"),("2026-10-15","Melbourne","Rod Laver Arena"),("2026-10-16","Melbourne","Rod Laver Arena"),("2026-10-17","Melbourne","Rod Laver Arena"),
  ("2026-10-19","Sydney","Qudos Bank Arena"),("2026-10-20","Sydney","Qudos Bank Arena"),("2026-10-21","Sydney","Qudos Bank Arena"),
  ("2026-10-24","Perth","RAC Arena"),("2026-10-25","Perth","RAC Arena")]),
 ("jaychou-2026","Jay Chou","International","Carnival World Tour","austadiums",[
  ("2026-10-17","Melbourne","Marvel Stadium")]),
 ("5sos-2026","5 Seconds of Summer","Australian","2026 arena tour","austadiums",[
  ("2026-10-30","Sydney","Qudos Bank Arena"),("2026-11-02","Melbourne","Rod Laver Arena")]),
 ("foo-2026","Foo Fighters","International","2026 Australia stadium tour","noise11 + austadiums",[
  ("2026-11-05","Brisbane","Suncorp Stadium"),("2026-11-07","Townsville","Queensland Country Bank Stadium"),("2026-11-10","Sydney","Accor Stadium"),
  ("2026-11-12","Newcastle","McDonald Jones Stadium"),("2026-11-14","Melbourne","Marvel Stadium"),("2026-11-16","Melbourne","Crown Live"),("2026-11-17","Adelaide","Coopers Stadium")]),
 ("robbie-2026","Robbie Williams","International","Britpop Tour","austadiums",[
  ("2026-11-07","Adelaide","Adelaide Oval"),("2026-11-11","Melbourne","Marvel Stadium"),("2026-11-14","Sydney","Accor Stadium"),
  ("2026-11-17","Newcastle","McDonald Jones Stadium"),("2026-11-20","Brisbane","Suncorp Stadium")]),
 ("maiden-2026","Iron Maiden","International","Run For Your Lives World Tour","austadiums",[
  ("2026-11-11","Adelaide","Adelaide Entertainment Centre"),("2026-11-13","Melbourne","AAMI Park"),("2026-11-15","Sydney","Allianz Stadium"),
  ("2026-11-18","Brisbane","Brisbane Entertainment Centre"),("2026-11-19","Brisbane","Brisbane Entertainment Centre")]),
 ("styles-2026","Harry Styles","International","2026 stadium tour (Melbourne leg; Sydney 12-13 Dec still to come)","austadiums",[
  ("2026-11-27","Melbourne","Marvel Stadium"),("2026-11-28","Melbourne","Marvel Stadium"),("2026-12-02","Melbourne","Marvel Stadium"),("2026-12-04","Melbourne","Marvel Stadium")]),
 ("gnr-2026","Guns N' Roses","International","2026 Australian tour (Sydney 14 Dec still to come)","austadiums",[
  ("2026-11-29","Adelaide","Adelaide Parklands Street Circuit"),("2026-12-02","Townsville","Queensland Country Bank Stadium"),("2026-12-05","Brisbane","Suncorp Stadium"),
  ("2026-12-08","Newcastle","McDonald Jones Stadium"),("2026-12-11","Melbourne","Marvel Stadium")]),
 ("qotsa-2026","Queens of the Stone Age","International","2026 Australian tour (rest still to come)","austadiums",[
  ("2026-12-08","Adelaide","The Drive"),("2026-12-11","Hobart","MyState Bank Arena")]),
]

# Known attendance per show (austadiums crowds page). Others are estimated from venue capacity.
CROWDS = {
 ("rhcp-2023","2023-01-29"):46835,("rhcp-2023","2023-02-07"):54343,("rhcp-2023","2023-02-09"):46313,
 ("sheeran-2023","2023-02-17"):57000,("sheeran-2023","2023-02-18"):57000,("sheeran-2023","2023-02-19"):57000,
 ("sheeran-2023","2023-02-24"):85000,("sheeran-2023","2023-02-25"):85000,("sheeran-2023","2023-03-02"):108000,
 ("sheeran-2023","2023-03-03"):109500,("sheeran-2023","2023-03-07"):60000,("sheeran-2023","2023-03-12"):73092,
 ("styles-2023","2023-02-24"):56679,("styles-2023","2023-02-25"):58150,("styles-2023","2023-02-28"):50000,
 ("styles-2023","2023-03-03"):70000,("styles-2023","2023-03-04"):72000,
 ("mccartney-2023","2023-10-21"):52000,("robbie-2023","2023-11-16"):38000,("robbie-2023","2023-11-22"):30000,("robbie-2023","2023-11-23"):30000,
 ("swift-2024","2024-02-16"):96000,("swift-2024","2024-02-17"):96000,("swift-2024","2024-02-18"):96000,
 ("swift-2024","2024-02-23"):81000,("swift-2024","2024-02-24"):81000,("swift-2024","2024-02-25"):81000,("swift-2024","2024-02-26"):81000,
 ("pink-2024","2024-02-23"):60000,("pink-2024","2024-02-24"):60000,("travis-2024","2024-10-18"):41814,
 **{("coldplay-2024",d):56750 for d in ["2024-10-30","2024-10-31","2024-11-02","2024-11-03"]},
 **{("coldplay-2024",d):84694 for d in ["2024-11-06","2024-11-07","2024-11-09","2024-11-10"]},
 ("combs-2025","2025-02-07"):55000,("combs-2025","2025-02-08"):55000,
 **{("oasis-2025",d):60000 for d in ["2025-10-31","2025-11-01","2025-11-04"]},("metallica-2025","2025-11-15"):70000,
 ("foo-launceston-2026","2026-01-24"):25157,
 ("sheeran-2026","2026-02-26"):53985,("sheeran-2026","2026-02-27"):60305,("sheeran-2026","2026-02-28"):61365,
 ("badbunny-2026","2026-02-28"):45000,("badbunny-2026","2026-03-01"):45000,("domdolla","2026-09-24"):60000,("jaychou-2026","2026-10-17"):32000,
}

# Rough concert capacity by venue (used when no reported crowd). type: stadium | arena | outdoor
VENUES = {
 "MCG":(100000,"stadium"),"Accor Stadium":(80000,"stadium"),"Optus Stadium":(65000,"stadium"),"Marvel Stadium":(56000,"stadium"),
 "Suncorp Stadium":(52000,"stadium"),"Adelaide Oval":(55000,"stadium"),"Allianz Stadium":(42000,"stadium"),"Engie Stadium":(42000,"stadium"),
 "People First Stadium":(45000,"stadium"),"McDonald Jones Stadium":(33000,"stadium"),"AAMI Park":(30000,"stadium"),"HBF Park":(25000,"stadium"),
 "Coopers Stadium":(25000,"stadium"),"Queensland Country Bank Stadium":(25000,"stadium"),"UTAS Stadium":(25000,"stadium"),
 "Adelaide Parklands Street Circuit":(40000,"outdoor"),"Sidney Myer Music Bowl":(12000,"outdoor"),"The Drive":(6000,"outdoor"),
 "Rod Laver Arena":(14500,"arena"),"Qudos Bank Arena":(20000,"arena"),"Brisbane Entertainment Centre":(13000,"arena"),"RAC Arena":(15000,"arena"),
 "Adelaide Entertainment Centre":(10500,"arena"),"MyState Bank Arena":(6500,"arena"),"Sydney Entertainment Centre (TikTok)":(8000,"arena"),"Crown Live":(8000,"arena"),
}
