import json
A = []
def add(p, att, label, note, code, fixed=None):
    A.append({"seq": len(A)+1, "problem": p, "attempt": att, "label": label, "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})

c = """
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int total;
    for (int i = 0; i < n; i++) {
        total += i;
    }
    cout << total << endl;
    return 0;
}
"""
add("CP01",1,"CPP_UNINITIALIZED_VAR","The accumulator total is never set to 0 before the loop adds to it.",c,c.replace("int total;","int total = 0;"))
add("CP01",2,"CORRECT","passes","""
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int total = 0;
    for (int i = 0; i < n; i++) {
        total += i;
    }
    cout << total << endl;
    return 0;
}
""")
c = """
#include <bits/stdc++.h>
using namespace std;
int main(){
    int x;
    cin>>x;
    if(x = 0){
        cout<<"ZERO"<<endl;
    } else {
        cout<<"NONZERO"<<endl;
    }
}
"""
add("CP06",1,"CPP_ASSIGN_VS_COMPARE","The condition assigns 0 to x instead of comparing, so it always prints NONZERO.",c,c.replace("if(x = 0)","if(x == 0)"))
add("CP06",2,"CORRECT","passes","""
#include <bits/stdc++.h>
using namespace std;
int main(){
    int x;
    cin>>x;
    if(x == 0){
        cout<<"ZERO"<<endl;
    } else {
        cout<<"NONZERO"<<endl;
    }
}
""")
c = """
#include <iostream>
using namespace std;

int main() {
    int x;
    cin >> x;
    // closed range so 1 and 10 both count
    if (1 <= x <= 10)
        cout << "IN" << endl;
    else
        cout << "OUT" << endl;
    return 0;
}
"""
add("CP05",1,"CPP_RANGE_CHECK","The chained comparison 1 <= x <= 10 is always true in C++, so every x prints IN.",c,c.replace("if (1 <= x <= 10)","if (1 <= x && x <= 10)"))
c = """
#include <iostream>
using namespace std;

int main() {
    int x;
    cout << "Enter a number: ";
    cin >> x;
    // closed range so 1 and 10 both count
    if (1 <= x && x <= 10)
        cout << "IN" << endl;
    else
        cout << "OUT" << endl;
    return 0;
}
"""
add("CP05",2,"OTHER_ERROR","It prints an input prompt before the answer, so the output does not match the expected format.",c,c.replace('    cout << "Enter a number: ";\n',''))
c = """
#include <iostream>
using namespace std;

int twice(int x) {
    cout << x * 2 << endl;
    return 0;
}

int main() {
    int x;
    cin >> x;
    cout << twice(x) + 1 << endl;
    return 0;
}
"""
add("CP03",1,"M03_MISSING_RETURN","twice prints x*2 and returns 0, so main prints the doubled value and then 1.",c,c.replace("    cout << x * 2 << endl;\n    return 0;","    return x * 2;"))
add("CP03",2,"CORRECT","passes","""
#include <iostream>
using namespace std;

int twice(int x) {
    return x * 2;
}

int main() {
    int x;
    cin >> x;
    cout << twice(x) + 1 << endl;
    return 0;
}
""")
c = """
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> nums(n);
    for (int i = 0; i < n; i++) cin >> nums[i];
    if (n == 0) {
        cout << "NONE" << endl;
        return 0;
    }
    int biggest = 0;
    for (int v : nums) {
        if (v > biggest) biggest = v;
    }
    cout << biggest << endl;
    return 0;
}
"""
add("CP02",1,"OTHER_ERROR","The maximum starts at 0, so when every value is negative it prints 0.",c,c.replace("int biggest = 0;","int biggest = nums[0];"))
add("CP02",2,"CORRECT","passes","""
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> nums(n);
    for (int i = 0; i < n; i++) cin >> nums[i];
    if (n == 0) {
        cout << "NONE" << endl;
        return 0;
    }
    int biggest = nums[0];
    for (int v : nums) {
        if (v > biggest) biggest = v;
    }
    cout << biggest << endl;
    return 0;
}
""")
c = """
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    int sum = 0;
    for (int i = 0; i < n; i++) {
        sum = sum + i * i;
    }
    printf("%d\\n", sum);
    return 0;
}
"""
f = """
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    long long sum = 0;
    for (long long i = 0; i < n; i++) {
        sum = sum + i * i;
    }
    printf("%lld\\n", sum);
    return 0;
}
"""
add("CP09",1,"CPP_INT_OVERFLOW","The sum (and i*i) is kept in int, which overflows for large n.",c,f)
c = """
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    long long sum = 0;
    for (int i = 0; i < n; i++) {
        sum = sum + i * i;
    }
    printf("%lld\\n", sum);
    return 0;
}
"""
add("CP09",2,"CPP_INT_OVERFLOW","sum is now long long but i*i is still computed in int and overflows once i passes about 46340.",c,c.replace("sum + i * i","sum + (long long)i * i"))
add("CP09",3,"CORRECT","passes","""
#include <cstdio>

int main() {
    int n;
    scanf("%d", &n);
    long long sum = 0;
    for (long long i = 0; i < n; i++) {
        sum = sum + i * i;
    }
    printf("%lld\\n", sum);
    return 0;
}
""")
c = """
#include <iostream>
using namespace std;

int main() {
    int n, k;
    cin >> n >> k;
    int count = 0;
    for (int i = 0; i <= n; i++) {
        if (i % k == 0) {
            count++;
        }
    }
    cout << count << endl;
}
"""
add("CP10",1,"CPP_LOOP_BOUNDARY","The loop runs while i <= n, so it also checks n itself, which is outside the exclusive range.",c,c.replace("i <= n","i < n"))
c = """
#include <iostream>
#include <vector>
using namespace std;

int main(){
  int n; cin >> n;
  vector<int> a(n);
  for (int i=0;i<n;i++) cin >> a[i];
  int t; cin >> t;
  int pos = -1;
  for (int i=0;i<n;i++){
    if (a[i] = t){
      pos = i;
      break;
    }
  }
  if (pos == -1) cout << "NOT FOUND" << endl;
  else cout << pos << endl;
  return 0;
}
"""
add("CP08",1,"CPP_ASSIGN_VS_COMPARE","a[i] = t assigns instead of comparing, so any nonzero target is 'found' at position 0.",c,c.replace("if (a[i] = t)","if (a[i] == t)"))
c = """
#include <iostream>
#include <vector>
using namespace std;

int main(){
  int n; cin >> n;
  vector<int> a(n);
  for (int i=0;i<n;i++) cin >> a[i];
  int t; cin >> t;
  bool found = false;
  int ans = 0;
  for (int i=0;i<n;i++){
    if (a[i] == t){
      found = true;
      ans = a[i];
      break;
    }
  }
  if (!found) cout << "NOT FOUND" << endl;
  else cout << ans << endl;
  return 0;
}
"""
add("CP08",2,"M02_INDEX_VALUE","It stores and prints the matching value a[i] instead of its position i.",c,c.replace("ans = a[i];","ans = i;"))
c = """
#include <stdio.h>

int main() {
    int n, t;
    scanf("%d", &n);
    int a[100005];
    for (int i = 0; i < n; i++) scanf("%d", &a[i]);
    scanf("%d", &t);
    int cnt;
    for (int i = 0; i < n; i++) {
        if (a[i] == t) cnt++;
    }
    printf("%d\\n", cnt);
    return 0;
}
"""
add("CP15",1,"CPP_UNINITIALIZED_VAR","The counter cnt is never initialised to 0 before it is incremented.",c,c.replace("int cnt;","int cnt = 0;"))
c = """
#include <stdio.h>

int main() {
    int n, t;
    scanf("%d", &n);
    int a[100005];
    for (int i = 0; i < n; i++) scanf("%d", &a[i]);
    scanf("%d", &t);
    int cnt = 0;
    for (int i = 0; i < n; i++) {
        if (a[i] == t) {
            cnt++;
            break;
        }
    }
    printf("%d\\n", cnt);
    return 0;
}
"""
add("CP15",2,"OTHER_ERROR","The loop breaks at the first match, so the count is never more than 1.",c,c.replace("            cnt++;\n            break;\n","            cnt++;\n"))
c = """
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    // print n-1 down to 0, one per line
    for (int i = 0; i < n; i++) {
        cout << i << "\\n";
    }
    return 0;
}
"""
add("CP11",1,"CPP_WRONG_LOOP_DIR","The loop counts up from 0 to n-1 instead of down from n-1 to 0.",c,c.replace("for (int i = 0; i < n; i++)","for (int i = n - 1; i >= 0; i--)"))
c = """
#include <iostream>
using namespace std;

int absolute_value(int x) {
    if (x < 0) {
        cout << -x << endl;
    } else {
        cout << x << endl;
    }
    return x;
}

int main() {
    int x;
    cin >> x;
    cout << absolute_value(x) << endl;
    return 0;
}
"""
add("CP17",1,"M03_MISSING_RETURN","absolute_value prints |x| itself and returns x unchanged, so main prints an extra (sometimes negative) line.",c,c.replace("        cout << -x << endl;","        return -x;").replace("        cout << x << endl;","        return x;"))
c = """
#include <bits/stdc++.h>
using namespace std;

int gcd(int a, int b) {
    while (b != 0) {
        int r = a % b;
        a = b;
    }
    return a;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
    return 0;
}
"""
add("CP20",1,"CPP_STALE_EXIT","The loop checks b != 0 but never updates b, so it never ends.",c,c.replace("        a = b;\n","        a = b;\n        b = r;\n"))
add("CP20",2,"CORRECT","passes","""
#include <bits/stdc++.h>
using namespace std;

int gcd(int a, int b) {
    while (b != 0) {
        int r = a % b;
        a = b;
        b = r;
    }
    return a;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
    return 0;
}
""")
c = """
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) cin >> v[i];
    sort(v.begin(), v.end());
    cout << v[(n + 1) / 2] << endl;
    return 0;
}
"""
add("CP16",1,"CPP_OFF_BY_ONE","The middle index is computed as (n+1)/2, one past the real middle n/2.",c,c.replace("v[(n + 1) / 2]","v[n / 2]"))
c = """
#include <iostream>
using namespace std;

int main() {
    int w;
    cin >> w;
    if (w >= 1 && w <= 500) {
        cout << 5 << endl;
    } else if (w >= 501 && w <= 2000) {
        cout << 10 << endl;
    } else if (w >= 2001 && w <= 10000) {
        cout << 20 << endl;
    } else {
        cout << 0 << endl;
    }
    return 0;
}
"""
add("CP26",1,"OTHER_ERROR","Weights outside every band print 0 instead of the required -1.",c,c.replace("cout << 0 << endl;","cout << -1 << endl;"))
c = """
#include <iostream>
using namespace std;

int main() {
    int t;
    cin >> t;
    if (t <= 0) {
        cout << "Solid" << endl;
    } else if (t >= 1 && t <= 99) {
        cout << "Liquid" << endl;
    } else {
        cout << "Gas" << endl;
    }
    return 0;
}
"""
add("CP27",1,"OTHER_ERROR","The states are printed in title case instead of capital letters.",c,c.replace('"Solid"','"SOLID"').replace('"Liquid"','"LIQUID"').replace('"Gas"','"GAS"'))

for a in A:
    if a["fixed_code"] is not None:
        assert a["fixed_code"] != a["code"], a["seq"]
json.dump({"student":"maya","attempts":A}, open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "student_maya.json"),"w",encoding="utf8"), indent=1)
print(len(A))
