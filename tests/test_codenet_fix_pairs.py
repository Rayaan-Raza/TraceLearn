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


@pytest.mark.parametrize("old, new, want", [
    # the loop's exit variable never changes; the fix adds its update
    ("int i=0; while(i<n){ s+=a[i]; }", "int i=0; while(i<n){ s+=a[i]; i++; }", "loop exit update added"),
    ("while(n>0){ s+=n%10; }", "while(n>0){ s+=n%10; n/=10; }", "loop exit update added"),
    ("while(x!=1){ if(x%2==0){ c++; } }", "while(x!=1){ if(x%2==0){ c++; x/=2; } }", "loop exit update added"),
    ("do{ s+=n%10; }while(n>0);", "do{ s+=n%10; n/=10; }while(n>0);", "loop exit update added"),
    ("for(int i=0;i<n;){ s+=i; }", "for(int i=0;i<n;i++){ s+=i; }", "loop exit update added"),
    ("for(int j=0;i<n;j++){ s+=j; }", "for(int j=0;j<n;j++){ s+=j; }", "loop tests the stepped variable"),
    ("for(i=1;1<=n;i++){ s+=i; }", "for(i=1;i<=n;i++){ s+=i; }", "loop tests the stepped variable"),
    ("while(n>0) s+=n%10;", "while(n>0){ s+=n%10; n/=10; }", "loop exit update added"),
    ("while(n>0) s+=f(n);", "while(n>0){ s+=f(n); n--; }", "loop exit update added"),
    ("while(n>0) if(n%2) s++;", "while(n>0){ if(n%2) s++; n--; }", None),
    ("while(l<r){ s+=a[l]; }", "while(l<r){ s+=a[l]; l++; r--; }", "loop exit update added"),
    ("for(int j=0;i<n;++j){ s+=j; }", "for(int j=0;i<n;++j, ++i){ s+=j; }", "loop exit update added"),
    ("for(int j=c;j<26;++i){ s+=j; }", "for(int j=c;j<26;++j){ s+=j; }", "loop update moves the tested variable"),
    ("for(j=i*i;j<=X;i*=i){ s+=j; }", "for(j=i*i;j<=X;j*=i){ s+=j; }", "loop update moves the tested variable"),
    ("while(i<n){ s+=a[i]; j++; }", "while(i<n){ s+=a[i]; i++; }", "loop update moves the tested variable"),
    ("for(int i=0;i<n;i++){ s+=a[i]; }", "for(int i=0;i<n;i++){ s+=a[j]; }", None),
    ("for(int i=0;i<n;i++){ j++; }", "for(int i=0;i<n;i++){ i++; }", None),
    ("for(int i=0;i<n;i++){ s+=i; }", "for(int i=0;i<n;i++, k++){ s+=i; }", None),
    # the loop already moves the variable, or the update is not one the condition reads
    ("int i=0; while(i<n){ i+=2; }", "int i=0; while(i<n){ i+=2; i++; }", None),
    ("while(i<n){ s+=a[i]; i++; }", "while(i<n){ s+=a[i]; i++; c++; }", None),
    ("while(cin>>x){ s+=x; }", "while(cin>>x){ s+=x; x++; }", None),
    ("for(int i=0;i<n;i++){ s+=i; }", "for(int i=0;i<n;i++){ s+=i; s++; }", None),
    ("for(int j=0;i<n;j++){ s+=j; i++; }", "for(int j=0;j<n;j++){ s+=j; i++; }", None),
    ("if(i<n){ s+=1; }", "if(i<n){ s+=1; i++; }", None),
])
def test_stale_exit_rule(old, new, want):
    got = label(W(old), W(new))
    if want is None:
        assert got is None or got[0] != "CPP_STALE_EXIT"
    else:
        assert got and got[0] == "CPP_STALE_EXIT" and got[1].startswith(want)


@pytest.mark.parametrize("old, new, want", [
    ("ll sum; for(int i=0;i<n;i++) sum+=a[i];", "ll sum = 0; for(int i=0;i<n;i++) sum+=a[i];", "declaration initialiser added"),
    ("int a = 0, b; b+=a;", "int a = 0, b = 0; b+=a;", "declaration initialiser added"),
    ("int cnt[26]; cnt[0]++;", "int cnt[26] = {}; cnt[0]++;", "array initialiser added"),
    ("int cnt[26]; cnt[0]++;", "int cnt[26] = {0}; cnt[0]++;", "array initialiser added"),
    ("int ans; ans+=1;", "int ans = 0; ans+=1;", "initialiser added"),
    ("ans = 1; f(ans);", "ans = 1; f(ans = 0);", None),
])
def test_uninitialised_rules(old, new, want):
    got = label(W(old), W(new))
    if want is None:
        assert got is None or got[0] != "CPP_UNINITIALIZED_VAR"
    else:
        assert got and got[0] == "CPP_UNINITIALIZED_VAR" and got[1].startswith(want)


@pytest.mark.parametrize("code, tok, want", [
    ("int main(){ for(int i=0;i<=n;i++) s=1; }", "<=", "for"),   # a ';' in the header does not stop the search
    ("int main(){ x=1; y = a<b; }", "<", ""),
    ("int main(){ while(x) z=1; y=a<b; }", "<", ""),
    ("int main(){ if(f(a)<3) s=1; }", "<", "if"),
])
def test_enclosing_header(code, tok, want):
    t = tokens(code)
    assert enclosing(t, t.index(tok)) == want
