"""Fatos dos Pokémon para as bandeiras do santuário: nome, tipos, formas, bolas e a numeração da 9ª geração.

Tabela mínima escrita à mão para este repositório, sem arte, sem textos dos jogos e sem código de terceiros.
São só fatos: o nome oficial em inglês (o mesmo em português), os tipos atuais e o número da Pokédex nacional.

- ``ESPECIES[n]``: ``(nome, tipos)`` do número nacional ``n`` (1 a 1025);
- ``nacional_de_interno9``: Scarlet/Violet e Legends Z-A gravam outro número a partir de 917 (a ordem em que
  as espécies entraram no jogo). A lista ``_INTERNOS_9`` está nessa ordem, pelo nome;
- ``tipos(n, forma)`` e ``nome_forma(n, forma)``: regionais, Mega e as outras formas que mudam o tipo. Forma
  que não está aqui fica com os tipos da espécie.
"""
from __future__ import annotations

TIPO = {
    "N": "normal", "F": "fogo", "A": "agua", "G": "planta", "E": "eletrico", "I": "gelo", "L": "lutador",
    "V": "venenoso", "T": "terra", "W": "voador", "P": "psiquico", "B": "inseto", "R": "pedra",
    "H": "fantasma", "D": "dragao", "S": "sombrio", "M": "aco", "K": "fada",
}

# "Nome:tipos" na ordem da Pokédex nacional; "_" é espaço
_TEXTO = """
Bulbasaur:GV Ivysaur:GV Venusaur:GV Charmander:F Charmeleon:F Charizard:FW Squirtle:A Wartortle:A
Blastoise:A Caterpie:B Metapod:B Butterfree:BW Weedle:BV Kakuna:BV Beedrill:BV Pidgey:NW Pidgeotto:NW
Pidgeot:NW Rattata:N Raticate:N Spearow:NW Fearow:NW Ekans:V Arbok:V Pikachu:E Raichu:E Sandshrew:T
Sandslash:T Nidoran♀:V Nidorina:V Nidoqueen:VT Nidoran♂:V Nidorino:V Nidoking:VT Clefairy:K Clefable:K
Vulpix:F Ninetales:F Jigglypuff:NK Wigglytuff:NK Zubat:VW Golbat:VW Oddish:GV Gloom:GV Vileplume:GV Paras:BG
Parasect:BG Venonat:BV Venomoth:BV Diglett:T Dugtrio:T Meowth:N Persian:N Psyduck:A Golduck:A Mankey:L
Primeape:L Growlithe:F Arcanine:F Poliwag:A Poliwhirl:A Poliwrath:AL Abra:P Kadabra:P Alakazam:P Machop:L
Machoke:L Machamp:L Bellsprout:GV Weepinbell:GV Victreebel:GV Tentacool:AV Tentacruel:AV Geodude:RT
Graveler:RT Golem:RT Ponyta:F Rapidash:F Slowpoke:AP Slowbro:AP Magnemite:EM Magneton:EM Farfetch’d:NW
Doduo:NW Dodrio:NW Seel:A Dewgong:AI Grimer:V Muk:V Shellder:A Cloyster:AI Gastly:HV Haunter:HV Gengar:HV
Onix:RT Drowzee:P Hypno:P Krabby:A Kingler:A Voltorb:E Electrode:E Exeggcute:GP Exeggutor:GP Cubone:T
Marowak:T Hitmonlee:L Hitmonchan:L Lickitung:N Koffing:V Weezing:V Rhyhorn:TR Rhydon:TR Chansey:N Tangela:G
Kangaskhan:N Horsea:A Seadra:A Goldeen:A Seaking:A Staryu:A Starmie:AP Mr._Mime:PK Scyther:BW Jynx:IP
Electabuzz:E Magmar:F Pinsir:B Tauros:N Magikarp:A Gyarados:AW Lapras:AI Ditto:N Eevee:N Vaporeon:A
Jolteon:E Flareon:F Porygon:N Omanyte:RA Omastar:RA Kabuto:RA Kabutops:RA Aerodactyl:RW Snorlax:N
Articuno:IW Zapdos:EW Moltres:FW Dratini:D Dragonair:D Dragonite:DW Mewtwo:P Mew:P Chikorita:G Bayleef:G
Meganium:G Cyndaquil:F Quilava:F Typhlosion:F Totodile:A Croconaw:A Feraligatr:A Sentret:N Furret:N
Hoothoot:NW Noctowl:NW Ledyba:BW Ledian:BW Spinarak:BV Ariados:BV Crobat:VW Chinchou:AE Lanturn:AE Pichu:E
Cleffa:K Igglybuff:NK Togepi:K Togetic:KW Natu:PW Xatu:PW Mareep:E Flaaffy:E Ampharos:E Bellossom:G
Marill:AK Azumarill:AK Sudowoodo:R Politoed:A Hoppip:GW Skiploom:GW Jumpluff:GW Aipom:N Sunkern:G Sunflora:G
Yanma:BW Wooper:AT Quagsire:AT Espeon:P Umbreon:S Murkrow:SW Slowking:AP Misdreavus:H Unown:P Wobbuffet:P
Girafarig:NP Pineco:B Forretress:BM Dunsparce:N Gligar:TW Steelix:MT Snubbull:K Granbull:K Qwilfish:AV
Scizor:BM Shuckle:BR Heracross:BL Sneasel:SI Teddiursa:N Ursaring:N Slugma:F Magcargo:FR Swinub:IT
Piloswine:IT Corsola:AR Remoraid:A Octillery:A Delibird:IW Mantine:AW Skarmory:MW Houndour:SF Houndoom:SF
Kingdra:AD Phanpy:T Donphan:T Porygon2:N Stantler:N Smeargle:N Tyrogue:L Hitmontop:L Smoochum:IP Elekid:E
Magby:F Miltank:N Blissey:N Raikou:E Entei:F Suicune:A Larvitar:RT Pupitar:RT Tyranitar:RS Lugia:PW Ho-Oh:FW
Celebi:PG Treecko:G Grovyle:G Sceptile:G Torchic:F Combusken:FL Blaziken:FL Mudkip:A Marshtomp:AT
Swampert:AT Poochyena:S Mightyena:S Zigzagoon:N Linoone:N Wurmple:B Silcoon:B Beautifly:BW Cascoon:B
Dustox:BV Lotad:AG Lombre:AG Ludicolo:AG Seedot:G Nuzleaf:GS Shiftry:GS Taillow:NW Swellow:NW Wingull:AW
Pelipper:AW Ralts:PK Kirlia:PK Gardevoir:PK Surskit:BA Masquerain:BW Shroomish:G Breloom:GL Slakoth:N
Vigoroth:N Slaking:N Nincada:BT Ninjask:BW Shedinja:BH Whismur:N Loudred:N Exploud:N Makuhita:L Hariyama:L
Azurill:NK Nosepass:R Skitty:N Delcatty:N Sableye:SH Mawile:MK Aron:MR Lairon:MR Aggron:MR Meditite:LP
Medicham:LP Electrike:E Manectric:E Plusle:E Minun:E Volbeat:B Illumise:B Roselia:GV Gulpin:V Swalot:V
Carvanha:AS Sharpedo:AS Wailmer:A Wailord:A Numel:FT Camerupt:FT Torkoal:F Spoink:P Grumpig:P Spinda:N
Trapinch:T Vibrava:TD Flygon:TD Cacnea:G Cacturne:GS Swablu:NW Altaria:DW Zangoose:N Seviper:V Lunatone:RP
Solrock:RP Barboach:AT Whiscash:AT Corphish:A Crawdaunt:AS Baltoy:TP Claydol:TP Lileep:RG Cradily:RG
Anorith:RB Armaldo:RB Feebas:A Milotic:A Castform:N Kecleon:N Shuppet:H Banette:H Duskull:H Dusclops:H
Tropius:GW Chimecho:P Absol:S Wynaut:P Snorunt:I Glalie:I Spheal:IA Sealeo:IA Walrein:IA Clamperl:A
Huntail:A Gorebyss:A Relicanth:AR Luvdisc:A Bagon:D Shelgon:D Salamence:DW Beldum:MP Metang:MP Metagross:MP
Regirock:R Regice:I Registeel:M Latias:DP Latios:DP Kyogre:A Groudon:T Rayquaza:DW Jirachi:MP Deoxys:P
Turtwig:G Grotle:G Torterra:GT Chimchar:F Monferno:FL Infernape:FL Piplup:A Prinplup:A Empoleon:AM Starly:NW
Staravia:NW Staraptor:NW Bidoof:N Bibarel:NA Kricketot:B Kricketune:B Shinx:E Luxio:E Luxray:E Budew:GV
Roserade:GV Cranidos:R Rampardos:R Shieldon:RM Bastiodon:RM Burmy:B Wormadam:BG Mothim:BW Combee:BW
Vespiquen:BW Pachirisu:E Buizel:A Floatzel:A Cherubi:G Cherrim:G Shellos:A Gastrodon:AT Ambipom:N
Drifloon:HW Drifblim:HW Buneary:N Lopunny:N Mismagius:H Honchkrow:SW Glameow:N Purugly:N Chingling:P
Stunky:VS Skuntank:VS Bronzor:MP Bronzong:MP Bonsly:R Mime_Jr.:PK Happiny:N Chatot:NW Spiritomb:HS Gible:DT
Gabite:DT Garchomp:DT Munchlax:N Riolu:L Lucario:LM Hippopotas:T Hippowdon:T Skorupi:VB Drapion:VS
Croagunk:VL Toxicroak:VL Carnivine:G Finneon:A Lumineon:A Mantyke:AW Snover:GI Abomasnow:GI Weavile:SI
Magnezone:EM Lickilicky:N Rhyperior:TR Tangrowth:G Electivire:E Magmortar:F Togekiss:KW Yanmega:BW Leafeon:G
Glaceon:I Gliscor:TW Mamoswine:IT Porygon-Z:N Gallade:PL Probopass:RM Dusknoir:H Froslass:IH Rotom:EH Uxie:P
Mesprit:P Azelf:P Dialga:MD Palkia:AD Heatran:FM Regigigas:N Giratina:HD Cresselia:P Phione:A Manaphy:A
Darkrai:S Shaymin:G Arceus:N Victini:PF Snivy:G Servine:G Serperior:G Tepig:F Pignite:FL Emboar:FL
Oshawott:A Dewott:A Samurott:A Patrat:N Watchog:N Lillipup:N Herdier:N Stoutland:N Purrloin:S Liepard:S
Pansage:G Simisage:G Pansear:F Simisear:F Panpour:A Simipour:A Munna:P Musharna:P Pidove:NW Tranquill:NW
Unfezant:NW Blitzle:E Zebstrika:E Roggenrola:R Boldore:R Gigalith:R Woobat:PW Swoobat:PW Drilbur:T
Excadrill:TM Audino:N Timburr:L Gurdurr:L Conkeldurr:L Tympole:A Palpitoad:AT Seismitoad:AT Throh:L Sawk:L
Sewaddle:BG Swadloon:BG Leavanny:BG Venipede:BV Whirlipede:BV Scolipede:BV Cottonee:GK Whimsicott:GK
Petilil:G Lilligant:G Basculin:A Sandile:TS Krokorok:TS Krookodile:TS Darumaka:F Darmanitan:F Maractus:G
Dwebble:BR Crustle:BR Scraggy:SL Scrafty:SL Sigilyph:PW Yamask:H Cofagrigus:H Tirtouga:AR Carracosta:AR
Archen:RW Archeops:RW Trubbish:V Garbodor:V Zorua:S Zoroark:S Minccino:N Cinccino:N Gothita:P Gothorita:P
Gothitelle:P Solosis:P Duosion:P Reuniclus:P Ducklett:AW Swanna:AW Vanillite:I Vanillish:I Vanilluxe:I
Deerling:NG Sawsbuck:NG Emolga:EW Karrablast:B Escavalier:BM Foongus:GV Amoonguss:GV Frillish:AH
Jellicent:AH Alomomola:A Joltik:BE Galvantula:BE Ferroseed:GM Ferrothorn:GM Klink:M Klang:M Klinklang:M
Tynamo:E Eelektrik:E Eelektross:E Elgyem:P Beheeyem:P Litwick:HF Lampent:HF Chandelure:HF Axew:D Fraxure:D
Haxorus:D Cubchoo:I Beartic:I Cryogonal:I Shelmet:B Accelgor:B Stunfisk:TE Mienfoo:L Mienshao:L Druddigon:D
Golett:TH Golurk:TH Pawniard:SM Bisharp:SM Bouffalant:N Rufflet:NW Braviary:NW Vullaby:SW Mandibuzz:SW
Heatmor:F Durant:BM Deino:SD Zweilous:SD Hydreigon:SD Larvesta:BF Volcarona:BF Cobalion:ML Terrakion:RL
Virizion:GL Tornadus:W Thundurus:EW Reshiram:DF Zekrom:DE Landorus:TW Kyurem:DI Keldeo:AL Meloetta:NP
Genesect:BM Chespin:G Quilladin:G Chesnaught:GL Fennekin:F Braixen:F Delphox:FP Froakie:A Frogadier:A
Greninja:AS Bunnelby:N Diggersby:NT Fletchling:NW Fletchinder:FW Talonflame:FW Scatterbug:B Spewpa:B
Vivillon:BW Litleo:FN Pyroar:FN Flabébé:K Floette:K Florges:K Skiddo:G Gogoat:G Pancham:L Pangoro:LS
Furfrou:N Espurr:P Meowstic:P Honedge:MH Doublade:MH Aegislash:MH Spritzee:K Aromatisse:K Swirlix:K
Slurpuff:K Inkay:SP Malamar:SP Binacle:RA Barbaracle:RA Skrelp:VA Dragalge:VD Clauncher:A Clawitzer:A
Helioptile:EN Heliolisk:EN Tyrunt:RD Tyrantrum:RD Amaura:RI Aurorus:RI Sylveon:K Hawlucha:LW Dedenne:EK
Carbink:RK Goomy:D Sliggoo:D Goodra:D Klefki:MK Phantump:HG Trevenant:HG Pumpkaboo:HG Gourgeist:HG
Bergmite:I Avalugg:I Noibat:WD Noivern:WD Xerneas:K Yveltal:SW Zygarde:DT Diancie:RK Hoopa:PH Volcanion:FA
Rowlet:GW Dartrix:GW Decidueye:GH Litten:F Torracat:F Incineroar:FS Popplio:A Brionne:A Primarina:AK
Pikipek:NW Trumbeak:NW Toucannon:NW Yungoos:N Gumshoos:N Grubbin:B Charjabug:BE Vikavolt:BE Crabrawler:L
Crabominable:LI Oricorio:FW Cutiefly:BK Ribombee:BK Rockruff:R Lycanroc:R Wishiwashi:A Mareanie:VA
Toxapex:VA Mudbray:T Mudsdale:T Dewpider:AB Araquanid:AB Fomantis:G Lurantis:G Morelull:GK Shiinotic:GK
Salandit:VF Salazzle:VF Stufful:NL Bewear:NL Bounsweet:G Steenee:G Tsareena:G Comfey:K Oranguru:NP
Passimian:L Wimpod:BA Golisopod:BA Sandygast:HT Palossand:HT Pyukumuku:A Type:_Null:N Silvally:N Minior:RW
Komala:N Turtonator:FD Togedemaru:EM Mimikyu:HK Bruxish:AP Drampa:ND Dhelmise:HG Jangmo-o:D Hakamo-o:DL
Kommo-o:DL Tapu_Koko:EK Tapu_Lele:PK Tapu_Bulu:GK Tapu_Fini:AK Cosmog:P Cosmoem:P Solgaleo:PM Lunala:PH
Nihilego:RV Buzzwole:BL Pheromosa:BL Xurkitree:E Celesteela:MW Kartana:GM Guzzlord:SD Necrozma:P Magearna:MK
Marshadow:LH Poipole:V Naganadel:VD Stakataka:RM Blacephalon:FH Zeraora:E Meltan:M Melmetal:M Grookey:G
Thwackey:G Rillaboom:G Scorbunny:F Raboot:F Cinderace:F Sobble:A Drizzile:A Inteleon:A Skwovet:N Greedent:N
Rookidee:W Corvisquire:W Corviknight:WM Blipbug:B Dottler:BP Orbeetle:BP Nickit:S Thievul:S Gossifleur:G
Eldegoss:G Wooloo:N Dubwool:N Chewtle:A Drednaw:AR Yamper:E Boltund:E Rolycoly:R Carkol:RF Coalossal:RF
Applin:GD Flapple:GD Appletun:GD Silicobra:T Sandaconda:T Cramorant:WA Arrokuda:A Barraskewda:A Toxel:EV
Toxtricity:EV Sizzlipede:FB Centiskorch:FB Clobbopus:L Grapploct:L Sinistea:H Polteageist:H Hatenna:P
Hattrem:P Hatterene:PK Impidimp:SK Morgrem:SK Grimmsnarl:SK Obstagoon:SN Perrserker:M Cursola:H Sirfetch’d:L
Mr._Rime:IP Runerigus:TH Milcery:K Alcremie:K Falinks:L Pincurchin:E Snom:IB Frosmoth:IB Stonjourner:R
Eiscue:I Indeedee:PN Morpeko:ES Cufant:M Copperajah:M Dracozolt:ED Arctozolt:EI Dracovish:AD Arctovish:AI
Duraludon:MD Dreepy:DH Drakloak:DH Dragapult:DH Zacian:K Zamazenta:L Eternatus:VD Kubfu:L Urshifu:LS
Zarude:SG Regieleki:E Regidrago:D Glastrier:I Spectrier:H Calyrex:PG Wyrdeer:NP Kleavor:BR Ursaluna:TN
Basculegion:AH Sneasler:LV Overqwil:SV Enamorus:KW Sprigatito:G Floragato:G Meowscarada:GS Fuecoco:F
Crocalor:F Skeledirge:FH Quaxly:A Quaxwell:A Quaquaval:AL Lechonk:N Oinkologne:N Tarountula:B Spidops:B
Nymble:B Lokix:BS Pawmi:E Pawmo:EL Pawmot:EL Tandemaus:N Maushold:N Fidough:K Dachsbun:K Smoliv:GN Dolliv:GN
Arboliva:GN Squawkabilly:NW Nacli:R Naclstack:R Garganacl:R Charcadet:F Armarouge:FP Ceruledge:FH Tadbulb:E
Bellibolt:E Wattrel:EW Kilowattrel:EW Maschiff:S Mabosstiff:S Shroodle:VN Grafaiai:VN Bramblin:GH
Brambleghast:GH Toedscool:TG Toedscruel:TG Klawf:R Capsakid:G Scovillain:GF Rellor:B Rabsca:BP Flittle:P
Espathra:P Tinkatink:KM Tinkatuff:KM Tinkaton:KM Wiglett:A Wugtrio:A Bombirdier:WS Finizen:A Palafin:A
Varoom:MV Revavroom:MV Cyclizar:DN Orthworm:M Glimmet:RV Glimmora:RV Greavard:H Houndstone:H Flamigo:WL
Cetoddle:I Cetitan:I Veluza:AP Dondozo:A Tatsugiri:DA Annihilape:LH Clodsire:VT Farigiraf:NP Dudunsparce:N
Kingambit:SM Great_Tusk:TL Scream_Tail:KP Brute_Bonnet:GS Flutter_Mane:HK Slither_Wing:BL Sandy_Shocks:ET
Iron_Treads:TM Iron_Bundle:IA Iron_Hands:LE Iron_Jugulis:SW Iron_Moth:FV Iron_Thorns:RE Frigibax:DI
Arctibax:DI Baxcalibur:DI Gimmighoul:H Gholdengo:MH Wo-Chien:SG Chien-Pao:SI Ting-Lu:ST Chi-Yu:SF
Roaring_Moon:DS Iron_Valiant:KL Koraidon:LD Miraidon:ED Walking_Wake:AD Iron_Leaves:GP Dipplin:GD
Poltchageist:GH Sinistcha:GH Okidogi:VL Munkidori:VP Fezandipiti:VK Ogerpon:G Archaludon:MD Hydrapple:GD
Gouging_Fire:FD Raging_Bolt:ED Iron_Boulder:RP Iron_Crown:MP Terapagos:N Pecharunt:VH
"""


def _ler(texto: str) -> dict[int, tuple[str, tuple[str, ...]]]:
    out = {}
    for n, item in enumerate(texto.split(), 1):
        nome, letras = item.rsplit(":", 1)
        out[n] = (nome.replace("_", " "), tuple(TIPO[x] for x in letras))
    return out


#: número nacional → (nome, tipos)
ESPECIES = _ler(_TEXTO)
ULTIMA = len(ESPECIES)
_NUMERO = {nome: n for n, (nome, _) in ESPECIES.items()}

# 9ª geração: até 916 o número gravado é o nacional; daqui em diante, 917, 918, … nesta ordem
_INTERNOS_9 = tuple(x.replace("_", " ") for x in """
Dudunsparce Tarountula Spidops Nymble Lokix Rellor Rabsca Greavard Houndstone Flittle Espathra Farigiraf
Wiglett Wugtrio Dondozo Veluza Finizen Palafin Smoliv Dolliv Arboliva Capsakid Scovillain Tadbulb Bellibolt
Varoom Revavroom Orthworm Tandemaus Maushold Cetoddle Cetitan Frigibax Arctibax Baxcalibur Tatsugiri
Cyclizar Pawmi Pawmo Pawmot Wattrel Kilowattrel Bombirdier Squawkabilly Flamigo Klawf Nacli Naclstack
Garganacl Glimmet Glimmora Shroodle Grafaiai Fidough Dachsbun Maschiff Mabosstiff Bramblin Brambleghast
Gimmighoul Gholdengo Great_Tusk Brute_Bonnet Walking_Wake Sandy_Shocks Scream_Tail Flutter_Mane Slither_Wing
Roaring_Moon Iron_Treads Iron_Leaves Iron_Moth Iron_Hands Iron_Jugulis Iron_Thorns Iron_Bundle Iron_Valiant
Ting-Lu Chien-Pao Wo-Chien Chi-Yu Koraidon Miraidon Tinkatink Tinkatuff Tinkaton Charcadet Armarouge
Ceruledge Toedscool Toedscruel Kingambit Clodsire Annihilape Ogerpon Dipplin Hydrapple Okidogi Munkidori
Fezandipiti Gouging_Fire Raging_Bolt Iron_Crown Iron_Boulder Terapagos Pecharunt Archaludon Poltchageist
Sinistcha
""".split())
PRIMEIRO_INTERNO_9 = 917
_NACIONAL_9 = {PRIMEIRO_INTERNO_9 + i: _NUMERO[nome] for i, nome in enumerate(_INTERNOS_9)}


def nacional_de_interno9(interno: int) -> int | None:
    """Número gravado pela 9ª geração → nacional; None se não existe."""
    if 1 <= interno < PRIMEIRO_INTERNO_9:
        return interno
    return _NACIONAL_9.get(interno)


# formas que mudam o nome ou o tipo: (nacional, forma) → (nome da forma, letras dos tipos)
_FORMAS: dict[tuple[int, int], tuple[str, str]] = {}


def _formas(nome: str, texto: str) -> None:
    """``"19:SN 52/2:M"``: nacional, "/forma" (1 se faltar) e os tipos (vazio = os da espécie)."""
    for item in texto.split():
        chave, letras = item.split(":")
        n, _, f = chave.partition("/")
        _FORMAS[int(n), int(f or 1)] = (nome, letras)


_formas("Alola", """19:SN 20:SN 26:EP 27:IM 28:IM 37:I 38:IK 50:TM 51:TM 52:S 53:S 74:RE 75:RE 76:RE 88:VS
        89:VS 103:GD 105:FH""")
_formas("Galar", """52/2:M 77:P 78:PK 79:P 80/2:VP 83:L 110:VK 122:IP 144:PW 145:LW 146:SW 199:VP 222:H 263:SN
        264:SN 554:I 555/2:I 562:TH 618:TM""")
_formas("Hisui", """58:FR 59:FR 100:EG 101:EG 157:FH 211:SV 215:LV 503:AS 549:GL 570:NH 571:NH 628:PW 705:MD
        706:MD 713:IR 724:GL""")
_formas("Paldea", "128/1:L 128/2:LF 128/3:LA 194:VT")
_formas("Mega", """3: 9: 15: 18: 65: 80: 94: 115: 127:BW 130:AS 142: 181:ED 208: 212: 214: 229: 248: 254:GD
        257: 260: 282: 302: 303: 306:M 308: 310: 319: 323: 334:DK 354: 359: 362: 373: 376: 380: 381: 384:
        428:NL 445: 448: 460: 475: 531:NK 719:""")
# as Mega que estrearam em Legends Z-A (só espécies sem outra forma antes); de memória, não conferidas
_formas("Mega", """36:KW 71: 121: 149: 154:GK 160:AD 227: 478: 500: 530: 545: 560: 604: 609: 652: 655: 668:
        687: 689:RL 691: 701: 780: 870:""")
_formas("Mega X", "6/1:FD 150/1:PL")
_formas("Mega Y", "6/2:FW 150/2:P")
_formas("Primal", "382: 383:TF")
_formas("Zen", "555/1:FP 555/3:IF")
for _t, _n in enumerate("LWVTRBHMFAGEPIDSK", 1):  # Arceus e Silvally: a forma é o tipo
    _FORMAS[493, _t] = _FORMAS[773, _t] = (TIPO[_n], _n)
for _k, _v in {
    (351, 1): ("Sol", "F"), (351, 2): ("Chuva", "A"), (351, 3): ("Neve", "I"),
    (413, 1): ("Areia", "BT"), (413, 2): ("Lixo", "BM"),
    (479, 1): ("Calor", "EF"), (479, 2): ("Lavagem", "EA"), (479, 3): ("Gelo", "EI"),
    (479, 4): ("Ventilador", "EW"), (479, 5): ("Corte", "EG"),
    (492, 1): ("Céu", "GW"), (648, 1): ("Pirueta", "NL"), (720, 1): ("Libertado", "PS"),
    (741, 1): ("Pom-Pom", "EW"), (741, 2): ("Pa'u", "PW"), (741, 3): ("Sensu", "HW"),
    (800, 1): ("Juba", "PM"), (800, 2): ("Asas", "PH"), (800, 3): ("Ultra", "PD"),
    (888, 1): ("Coroado", "KM"), (889, 1): ("Coroado", "LM"), (892, 1): ("Golpe Fluido", "LA"),
    (898, 1): ("Cavaleiro do Gelo", "PI"), (898, 2): ("Cavaleiro Sombrio", "PH"),
    # as 4 máscaras e, de 4 a 7, as mesmas terastalizadas
    (1017, 1): ("Nascente", "GA"), (1017, 2): ("Fornalha", "GF"), (1017, 3): ("Alicerce", "GR"),
    (1017, 5): ("Nascente", "GA"), (1017, 6): ("Fornalha", "GF"), (1017, 7): ("Alicerce", "GR"),
}.items():
    _FORMAS[_k] = _v


def nome(nacional: int) -> str:
    return ESPECIES[nacional][0]


def tipos(nacional: int, forma: int = 0) -> tuple[str, ...]:
    """Um ou dois tipos (valores de ``TIPO``), já com a forma."""
    letras = _FORMAS.get((nacional, forma), ("", ""))[1]
    return tuple(TIPO[x] for x in letras) if letras else ESPECIES[nacional][1]


def nome_forma(nacional: int, forma: int) -> str:
    """"Alola", "Mega X", …; vazio na forma comum e nas que não estão na tabela (o número segue valendo)."""
    return _FORMAS.get((nacional, forma), ("", ""))[0]


#: id da bola no save → chave para o desenho da ponta da bandeira
BOLAS = dict(enumerate((
    "master", "ultra", "great", "poke", "safari", "net", "dive", "nest", "repeat", "timer",
    "luxury", "premier", "dusk", "heal", "quick", "cherish", "fast", "level", "lure", "heavy",
    "love", "friend", "moon", "sport", "dream", "beast", "strange",
    "hisui-poke", "hisui-great", "hisui-ultra", "hisui-feather",
    "hisui-wing", "hisui-jet", "hisui-heavy", "hisui-leaden", "hisui-gigaton", "hisui-origin"), 1))


def bola(b: int) -> str:
    """Chave da bola; id desconhecido = a comum."""
    return BOLAS.get(b, "poke")


__all__ = ["BOLAS", "ESPECIES", "TIPO", "ULTIMA", "bola", "nacional_de_interno9", "nome", "nome_forma",
           "tipos"]
