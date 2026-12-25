/**
 * Well-known places as a newcomer types them, and where they really are (general knowledge, not our
 * data). First-week visitors try these: the first suggestion has to be the famous one.
 * Scored by scripts/landmarks.ts.  region | typed | lon | lat | km allowed (default 2)
 */
export const LANDMARKS = `
gb|Kings Cross|-0.1239|51.5308
gb|London Bridge|-0.0863|51.5055
gb|Oxford Circus|-0.1419|51.5152
gb|Liverpool Street station|-0.0823|51.5178
gb|Heathrow Airport|-0.4543|51.47|4
gb|Manchester Piccadilly|-2.2309|53.4774
gb|Birmingham New Street|-1.8985|52.4778
gb|Leeds General Infirmary|-1.5517|53.8026
gb|Glasgow Central|-4.258|55.8587
gb|Cardiff Bay|-3.1636|51.4646|2
gb|University of Bristol|-2.6028|51.4584
gb|Addenbrooke's Hospital|0.1406|52.1751
us-ny|Times Square|-73.9855|40.758
us-ny|Grand Central|-73.9772|40.7527
us-ny|Wall Street|-74.0089|40.706
us-ny|Columbia University|-73.9626|40.8075
us-ny|JFK Airport|-73.7781|40.6413|4
us-ca|Union Station, Los Angeles|-118.2365|34.0562
us-ca|LAX|-118.4085|33.9416|4
us-ca|Stanford University|-122.1697|37.4275|3
us-ca|Embarcadero station|-122.397|37.7929
us-ca|UCLA|-118.4452|34.0689
us-ca|Downtown San Diego|-117.1611|32.7157|3
us-il|O'Hare Airport|-87.9073|41.9742|4
us-il|University of Chicago|-87.5987|41.7886
us-il|Millennium Park|-87.6226|41.8826
us-ma|South Station|-71.0552|42.3519
us-ma|MIT|-71.0921|42.3601
us-ma|Harvard Square|-71.119|42.3734
us-wa|Pike Place Market|-122.3425|47.6097
us-wa|University of Washington|-122.3035|47.6553
us-dc|The White House|-77.0365|38.8977
us-dc|Georgetown University|-77.0726|38.9076
us-pa|30th Street Station|-75.182|39.9557
us-pa|University of Pittsburgh|-79.9608|40.4444
us-ga|Hartsfield-Jackson Airport|-84.4277|33.6407|4
us-ga|Midtown Atlanta|-84.3833|33.7833|3
us-tx|Texas Medical Center|-95.3967|29.7079|3
us-tx|Downtown Dallas|-96.797|32.7767|3
us-fl|Miami International Airport|-80.287|25.7959|4
us-fl|Disney World|-81.5639|28.3852|8
us-co|University of Colorado Boulder|-105.2659|40.0076
us-mn|Mall of America|-93.2422|44.8549
us-tn|Vanderbilt University|-86.8027|36.1447
us-mi|University of Michigan|-83.7382|42.278|4
us-nv|Las Vegas Strip|-115.1728|36.1147|4
us-az|Sky Harbor Airport|-112.0116|33.4342|4
us-or|Pioneer Courthouse Square|-122.6793|45.5189
us-md|Johns Hopkins Hospital|-76.593|39.2966
ca|Toronto Union Station|-79.3806|43.6453
ca|University of Toronto|-79.3957|43.6629
ca|Yonge and Bloor|-79.3857|43.6709
ca|UBC|-123.246|49.2606|3
ca|Gare Centrale, Montréal|-73.5665|45.4999
ca|Parliament Hill, Ottawa|-75.7009|45.4236
ca|Calgary Tower|-114.0632|51.0443
ie|O'Connell Street, Dublin|-6.2603|53.3498
ie|Heuston Station|-6.2923|53.3464
ie|UCD|-6.2239|53.3078
ie|Cork University Hospital|-8.508|51.883
nir|Belfast City Hall|-5.9301|54.5965
nir|Grand Central Station Belfast|-5.9415|54.5945
nl|Amsterdam Centraal|4.9003|52.3791
nl|Rotterdam Centraal|4.4689|51.9244
nl|Schiphol|4.7639|52.3105|4
nl|Eindhoven University of Technology|5.4907|51.4486
be|Bruxelles-Central|4.3571|50.8455
be|Gare du Midi, Bruxelles|4.3365|50.8357
be|Antwerpen-Centraal|4.4214|51.2172
be|Grand-Place|4.3525|50.8467
lu|Gare de Luxembourg|6.134|49.6
lu|Luxembourg gare|6.134|49.6
lu|Place d'Armes|6.1296|49.6113
lu|Cloche d'Or|6.116|49.576|2
fr|Gare du Nord|2.3553|48.8809
fr|Gare de Lyon|2.3735|48.8443
fr|Gare Saint-Lazare|2.3249|48.8763
fr|Châtelet|2.3470|48.8586
fr|Vieux-Port, Marseille|5.3745|43.2951
fr|Place Bellecour|4.832|45.7578
fr|Gare de Bordeaux-Saint-Jean|-0.5561|44.8259
fr|Sorbonne|2.3431|48.8487|3
de|Berlin Hauptbahnhof|13.3694|52.525
de|Alexanderplatz|13.4132|52.5219
de|Hauptbahnhof Frankfurt|8.6638|50.1072
de|München Hbf|11.5583|48.1402
de|Köln Hauptbahnhof|6.9589|50.943
de|Charité|13.3777|52.5263|3
de|Potsdamer Platz|13.3759|52.5096
at|Wien Hauptbahnhof|16.3767|48.185
at|Stephansplatz|16.3725|48.2084
at|Salzburg Hauptbahnhof|13.0457|47.8131
ch|Zürich HB|8.5402|47.3782
ch|Paradeplatz|8.5389|47.3697
ch|Bern Bahnhof|7.4391|46.9489
ch|EPFL|6.5668|46.5191
es|Plaça de Catalunya|2.17|41.387
es|Plaça de Catalunya, Barcelona|2.17|41.387
es|Plaza de Cataluña, Barcelona|2.17|41.387
es|Puerta del Sol|-3.7037|40.4169
es|Atocha|-3.6906|40.4066
es|Estación de Atocha|-3.6906|40.4066
es|Sagrada Familia|2.1744|41.4036
es|Barcelona Sants|2.1401|41.3791
es|Hospital La Fe, Valencia|-0.3765|39.4435
es|Hospital Clínic, Barcelona|2.1525|41.3895
es|Santa Justa, Sevilla|-5.9754|37.3919
pt|Rossio|-9.1394|38.7139
pt|Gare do Oriente|-9.0985|38.7679
pt|Marquês de Pombal|-9.1499|38.7253
pt|São Bento, Porto|-8.6105|41.1456
pt|Aeroporto de Lisboa|-9.1354|38.7742|3
it|Milano Centrale|9.2042|45.4864
it|Duomo di Milano|9.1916|45.4641
it|Colosseo|12.4922|41.8902
it|Piazza Venezia|12.4823|41.8958
it|Stazione Centrale, Napoli|14.2726|40.8527
it|Santa Maria Novella, Firenze|11.2486|43.7763
it|Politecnico di Milano|9.2271|45.4781|7
pl|Dworzec Centralny|21.0031|52.2288
pl|Pałac Kultury i Nauki|21.0059|52.2319
pl|Kraków Główny|19.948|50.0677
pl|Rynek, Wrocław|17.0325|51.11
pl|Politechnika Warszawska|21.0106|52.2206
cz|Praha hlavní nádraží|14.4354|50.0831
cz|Staroměstské náměstí|14.4212|50.0875
cz|Karlovo náměstí|14.419|50.0757
ee|Vabaduse väljak|24.7453|59.4339
ee|Tallinna Tehnikaülikool|24.6717|59.3953
fi|Helsingin rautatieasema|24.9414|60.1719
fi|Helsinki Central Station|24.9414|60.1719
fi|Otaniemi|24.8277|60.1841
se|Stockholms centralstation|18.0586|59.3301
se|T-Centralen|18.0596|59.3313
se|Stureplan|18.0744|59.3357
se|Karolinska sjukhuset|18.0314|59.3483|3
no|Oslo S|10.7528|59.9109
no|Nationaltheatret|10.7331|59.9149
no|Aker Brygge|10.7247|59.9104
dk|Nørreport Station|12.5716|55.6833
dk|Nørreport|12.5716|55.6833
dk|Kongens Nytorv|12.5863|55.6795
dk|Rigshospitalet|12.5663|55.6963
dk|Københavns Hovedbanegård|12.5647|55.6727
is|Hlemmur|-21.9146|64.1431
is|Landspítali|-21.924|64.1378|4
au|Central Station, Sydney|151.2065|-33.8832
au|Southern Cross Station|144.9525|-37.8184
au|Circular Quay|151.2108|-33.8614
au|Royal Melbourne Hospital|144.9563|-37.7993
au|University of Queensland|153.0137|-27.4975
nz|Britomart|174.767|-36.8443
nz|Auckland Airport|174.7850|-37.0082|4
nz|Christchurch Hospital|172.6262|-43.5343
sg|Changi Airport|103.9893|1.3594|4
sg|Orchard|103.832|1.3041
sg|NUS|103.7764|1.2966|3
sg|Marina Bay Sands|103.8607|1.2834
hk|Tsim Sha Tsui|114.1722|22.2976
hk|Causeway Bay|114.1839|22.2803
hk|Hong Kong Airport|113.9185|22.308|4
mx|Ángel de la Independencia|-99.1677|19.427
mx|Zócalo|-99.1332|19.4326
mx|Santa Fe, Ciudad de México|-99.2609|19.3599|4
mx|Tec de Monterrey|-100.2895|25.6514|4
cl|Plaza de Armas|-70.6506|-33.4378
cl|Tobalaba|-70.6013|-33.4183
cl|Universidad de Chile|-70.6506|-33.444|3
br|Avenida Faria Lima|-46.6871|-23.5763|3
br|Estação da Luz|-46.6345|-23.5348
br|Praça da Sé|-46.6333|-23.5503
br|Aeroporto de Congonhas|-46.6564|-23.6261|3
br|Ipanema|-43.2048|-22.9838
br|Savassi|-43.9378|-19.9354
`.trim().split("\n").map((l) => { const [region, typed, lon, lat, within] = l.split("|"); return { region: region === "is" ? "isl" : region, typed, at: [Number(lon), Number(lat)] as [number, number], within: Number(within ?? 2) }; });
