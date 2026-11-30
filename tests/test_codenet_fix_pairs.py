"""The fix-pair labeller (scripts/mine_fix_pairs.py, scripts/mine_codenet_fix_pairs.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

from mine_codenet_fix_pairs import label  # noqa: E402
from mine_fix_pairs import enclosing, tokens  # noqa: E402


def W(body: str) -> str:
    return "#include<cstdio>\nint main(){\n" + body + "\nreturn 0;}\n"


@pytest.mark.parametrize("old, new, want", [
    ("for(int i=0;i<=n;i++){s+=a[i];}", "for(int i=0;i<n;i++){s+=a[i];}", "CPP_LOOP_BOUNDARY"),
    ("if(count > n){x=1;}", "if(count >= n){x=1;}", "CPP_RANGE_CHECK"),
    ("if(a==0){x=1;}", "if(a!=0){x=1;}", None),
    ("int num[10000];", "int num[100005];", "CPP_ARRAY_BOUNDS"),
    ("int ans1 = 0; int ans2 = 0;", "long long ans1 = 0; long long ans2 = 0;", "CPP_INT_OVERFLOW"),
    ("int ans; ans+=1;", "int ans = 0; ans+=1;", "CPP_UNINITIALIZED_VAR"),
    ('printf("0 %d\\n", r);', 'printf("1 %d\\n", r);', None),
    ('cout << "YES" << endl;', 'cout << "Yes" << endl;', "CPP_OUTPUT_FORMAT"),
    ("cout << ans;", "cout << ans << endl;", "CPP_OUTPUT_FORMAT"),
    ("x = (n-1)/(k-1);", "x = (n-1)/(k-1)+1;", "CPP_OFF_BY_ONE"),
    ("x = a*b;", "x = a+b;", None),
])
def test_label_reads_the_fix(old, new, want):
    got = label(W(old), W(new))
    assert (got[0] if got else None) == want


@pytest.mark.parametrize("code, tok, want", [
    ("int main(){ for(int i=0;i<=n;i++) s=1; }", "<=", "for"),   # a ';' in the header does not stop the search
    ("int main(){ x=1; y = a<b; }", "<", ""),
    ("int main(){ while(x) z=1; y=a<b; }", "<", ""),
    ("int main(){ if(f(a)<3) s=1; }", "<", "if"),
])
def test_enclosing_header(code, tok, want):
    t = tokens(code)
    assert enclosing(t, t.index(tok)) == want
