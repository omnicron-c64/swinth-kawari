"""Hand-set 5x7 solid glyphs in 8x8 cells for unexpanded hires sprites."""
GLYPHS = {
'A':'0E11111F111111','B':'1E11111E11111E','C':'0E11101010110E',
'D':'1E11111111111E','E':'1F10101E10101F','F':'1F10101E101010',
'G':'0E11101711110F','H':'1111111F111111','I':'0E04040404040E',
'J':'0702020212120C','K':'11121418141211','L':'1010101010101F',
'M':'111B1515111111','N':'11191513111111','O':'0E11111111110E',
'P':'1E11111E101010','Q':'0E11111115120D','R':'1E11111E141211',
'S':'0F10100E01011E','T':'1F040404040404','U':'1111111111110E',
'V':'11111111110A04','W':'11111115151B11','X':'11110A040A1111',
'Y':'11110A04040404','Z':'1F01020408101F',
'0':'0E11131519110E','1':'040C040404040E','2':'0E11010204081F',
'3':'1E01010E01011E','4':'02060A121F0202','5':'1F10101E01011E',
'6':'0E10101E11110E','7':'1F010204080808','8':'0E11110E11110E',
'9':'0E11110F01010E',' ':'00000000000000','/':'01010204081010',
'+':'0004041F040400','-':'0000001F000000','.':'00000000000C0C',
':':'000C0C000C0C00','*':'00150E1F0E1500','=':'00001F001F0000',
}


def font():
    return [v << 2 for code in range(32,96)
            for v in [*bytes.fromhex(GLYPHS.get(chr(code),GLYPHS[' '])),0]]


def templates(names):
    # Only the lower top-border row is within the TC64 NTSC RGB viewport.
    top=' '*24
    effects=[f'{i+1}:{name:<14} 1/9 AA+' for i,name in enumerate(names)]
    footer=['SWINTH V1.0 T1/9 SPEED1','1-9/SPACE MUSIC F1 FX',
            'F3 COLOR A AA +/- SPEED','T TAIL H/V F7 F5 STOP']
    footer=[s.ljust(24) for s in footer]
    assert len(top)==24 and all(len(s)==24 for s in effects+footer)
    return top,effects,footer
