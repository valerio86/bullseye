ID, TITLE, SUBTITLE, TAB = "franklin", "Benjamin Franklin's Birthday", "a Ben Franklin special", "Franklin"
DATE = "01-17"

PEOPLE = """Franklin Benjamin Ben Philadelphia Boston Paris London Pennsylvania France America
Jefferson Adams Washington Deborah William James Richard Saunders Silence Dogood Junto Gulf
Leyden Voltaire Lafayette"""

TERMS = """kite key lightning rod storm thunder electricity battery spark jar positive negative charge
experiment scientist inventor invention stove bifocals glasses spectacles lens odometer armonica glass
almanac proverb saying printer press print type newspaper gazette postmaster post mail library
fire insurance university academy declaration independence constitution revolution signer diplomat
ambassador treaty hundred dollar bill money penny saved earned time early bed rise healthy wealthy
wise taxes turkey eagle bird swimming fin daylight saving stream ocean current chess apprentice
brother candle soap tallow founding father fur cap bald autobiography virtue thirteen temperance
club hang together separately pen name liberty bell wet cloud rain flash conductor"""

DEEP = """leyden armonica odometer junto gazette tallow saunders dogood silence apprentice temperance
virtue thirteen gulf current conductor treaty diplomat ambassador voltaire lafayette deborah william
james fur cap bifocals signer academy insurance saving daylight separately"""

GROUPS = {
    "Franklin's names": "benjamin ben",
    "charges": "positive negative",
    "pen names": "silence saunders",
    "early to bed": "healthy wealthy wise",
}

LINKS = """
franklin: benjamin ben kite key lightning philadelphia boston almanac printer postmaster bifocals stove declaration hundred electricity inventor diplomat paris turkey
ben: benjamin
benjamin: hundred
hundred: dollar bill
dollar: bill
kite: key storm lightning string wet
key: lightning lock
lightning: rod storm flash thunder electricity conductor bolt
rod: conductor
storm: thunder cloud rain
electricity: battery spark charge current
battery: charge
leyden: jar
jar: electricity
spark: fire
charge: positive negative
experiment: scientist kite
inventor: invention stove bifocals odometer armonica rod
bifocals: glasses spectacles lens
armonica: glass
glass: lens
odometer: mile
stove: fire
almanac: richard saunders proverb
richard: saunders
proverb: saying
saved: penny earned
penny: saved
early: bed rise
bed: rise
healthy: wealthy
wealthy: wise
printer: press print type newspaper apprentice
newspaper: gazette press
apprentice: brother james
brother: james
silence: dogood
postmaster: post mail
library: book
fire: insurance
university: pennsylvania
philadelphia: pennsylvania liberty independence
liberty: bell
declaration: independence signer jefferson
jefferson: adams
adams: washington
constitution: signer
revolution: america independence
diplomat: ambassador treaty france
ambassador: france
paris: france treaty voltaire
voltaire: france
lafayette: france washington
france: fur
fur: cap
turkey: eagle bird
eagle: bird bald
swimming: fin
gulf: stream ocean current
stream: current
daylight: saving time
time: money
taxes: certain
hang: together separately
together: separately
chess: game
junto: club
founding: father
deborah: wife
virtue: thirteen temperance
autobiography: book
pen: name
candle: soap tallow
"""
LINKS += """
london: printer
william: son
constitution: philadelphia
glasses: spectacles
"""
