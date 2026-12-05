import json, sys

A = []

def add(problem, attempt, label, note, code, fixed):
    A.append({"seq": len(A) + 1, "problem": problem, "attempt": attempt, "label": label,
              "note": note, "code": code.lstrip("\n"), "fixed_code": fixed.lstrip("\n") if fixed else None})

# ---------- CP01 ----------
cp01_bug = r'''
#include <iostream>
using namespace std;

// adds up all the numbers below n
int sumBelow(int n) {
    int total = 0;
    for (int i = 0; i <= n; i++) {
        total = total + i;
    }
    return total;
}

int main() {
    int n;
    cin >> n;
    if (n == 0) {
        cout << 0 << endl;
    } else {
        int answer = sumBelow(n);
        cout << answer << endl;
    }
    return 0;
}
'''
cp01_ok = cp01_bug.replace("i <= n;", "i < n;")
add("CP01", 1, "CPP_LOOP_BOUNDARY", "my loop went up to n and included it, but n is not supposed to be in the sum", cp01_bug, cp01_ok)
add("CP01", 2, "CORRECT", "passes", cp01_ok, None)

# ---------- CP05 ----------
cp05_bug = r'''
#include <iostream>
using namespace std;

bool isInside(int x) {
    if (1 <= x <= 10) {
        return true;
    } else {
        return false;
    }
}

int main() {
    int x;
    cin >> x;
    bool inside = isInside(x);
    if (inside == true) {
        cout << "IN" << endl;
    } else {
        cout << "OUT" << endl;
    }
    return 0;
}
'''
cp05_ok = cp05_bug.replace("if (1 <= x <= 10) {", "if (1 <= x && x <= 10) {")
add("CP05", 1, "CPP_RANGE_CHECK", "wrote 1 <= x <= 10 the way we write it in maths class, 0 still came out IN", cp05_bug, cp05_ok)
add("CP05", 2, "CORRECT", "passes", cp05_ok, None)

# ---------- CP06 ----------
cp06_bug = r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    cin >> x;

    // check the number
    if (x = 0) {
        cout << "ZERO" << endl;
    } else {
        cout << "NONZERO" << endl;
    }

    return 0;
}
'''
cp06_ok = cp06_bug.replace("if (x = 0) {", "if (x == 0) {")
add("CP06", 1, "CPP_ASSIGN_VS_COMPARE", "typed one equals sign in the if so it always said NONZERO, even for 0", cp06_bug, cp06_ok)

# ---------- CP07 ----------
cp07_bug = r'''
#include <iostream>
using namespace std;

long long factorial(int n) {
    // n! = n * (n-1)!
    long long result = n * factorial(n - 1);
    return result;
}

int main() {
    int n;
    cin >> n;
    long long ans = factorial(n);
    cout << ans << endl;
    return 0;
}
'''
cp07_ok = cp07_bug.replace("""    // n! = n * (n-1)!
    long long result""", """    if (n <= 1) {
        return 1;
    }
    // n! = n * (n-1)!
    long long result""")
add("CP07", 1, "CPP_MISSING_BASE_CASE", "the function just keeps calling itself with smaller n and never stops, it crashes", cp07_bug, cp07_ok)
cp07_ok2 = r'''
#include <iostream>
using namespace std;

long long factorial(int n) {
    if (n <= 1) {
        // 0! and 1! are both 1
        return 1;
    } else {
        long long smaller = factorial(n - 1);
        return n * smaller;
    }
}

int main() {
    int n;
    cin >> n;
    cout << factorial(n) << endl;
    return 0;
}
'''
add("CP07", 2, "CORRECT", "passes", cp07_ok2, None)

# ---------- CP09 ----------
cp09_bug = r'''
#include <iostream>
using namespace std;

int square(int a) {
    return a * a;
}

int main() {
    int n;
    cin >> n;

    int sum = 0;
    int i = 0;
    while (i < n) {
        sum = sum + square(i);
        i++;
    }

    cout << sum << endl;
    return 0;
}
'''
cp09_ok = cp09_bug.replace("int square(int a)", "long long square(long long a)").replace("int sum = 0;", "long long sum = 0;")
add("CP09", 1, "CPP_INT_OVERFLOW", "worked on the small examples but for big n the sum doesn't fit in an int", cp09_bug, cp09_ok)

# ---------- CP13 ----------
cp13_bug = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

bool biggerFirst(int a, int b) {
    return a > b;
}

int main() {
    int n;
    cin >> n;
    vector<int> nums(n);
    for (int i = 0; i < n; i++) {
        cin >> nums[i];
    }

    // sort from biggest to smallest
    sort(nums.begin(), nums.end(), biggerFirst);

    if (n < 2) {
        cout << "NONE" << endl;
    } else {
        cout << nums[1] << endl;
    }
    return 0;
}
'''
cp13_ok = cp13_bug.replace("""    sort(nums.begin(), nums.end(), biggerFirst);
""", """    sort(nums.begin(), nums.end(), biggerFirst);
    nums.erase(unique(nums.begin(), nums.end()), nums.end());
    n = nums.size();
""")
add("CP13", 1, "OTHER_ERROR", "forgot the values have to be distinct, with 4 4 4 1 it printed 4 again", cp13_bug, cp13_ok)

# ---------- CP16 ----------
cp16_bug = r'''
#include <iostream>
#include <vector>
#include <algorithm>

int findMiddle(const std::vector<int>& v) {
    int middleIndex = v.size() / 2;
    return v[middleIndex];
}

int main() {
    int n;
    std::cin >> n;
    std::vector<int> values;
    for (int i = 0; i < n; i++) {
        int x;
        std::cin >> x;
        values.push_back(x);
    }

    int median = findMiddle(values);
    std::cout << median << std::endl;
    return 0;
}
'''
cp16_ok = cp16_bug.replace("""    int median = findMiddle(values);""", """    std::sort(values.begin(), values.end());
    int median = findMiddle(values);""")
add("CP16", 1, "OTHER_ERROR", "took the middle of the list as it was given, forgot to sort it first", cp16_bug, cp16_ok)

# ---------- CP18 ----------
cp18_bug = r'''
#include <iostream>
using namespace std;

int largest_of_three(int a, int b, int c) {
    int biggest;
    if (a >= b && a >= c) {
        biggest = a;
    } else if (b >= a && b >= c) {
        biggest = b;
    } else {
        biggest = c;
    }
    return biggest;
}

int main() {
    int a, b, c;
    cin >> a >> b >> c;
    int result = largest_of_three(a, b, c);
    cout << result << endl;
    return 0;
}
'''
cp18_ok = cp18_bug.replace("cout << result << endl;", "cout << result + 1 << endl;")
add("CP18", 1, "OTHER_ERROR", "printed the largest value but forgot the plus one the question asks for", cp18_bug, cp18_ok)

# ---------- CP21 ----------
cp21_bug = r'''
#include <iostream>
#include <vector>
using namespace std;

void printList(const vector<int>& v) {
    for (int i = 0; i < (int)v.size(); i++) {
        if (i > 0) {
            cout << " ";
        }
        cout << v[i];
    }
    cout << endl;
}

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) {
        cin >> v[i];
    }

    // build the shifted list
    vector<int> shifted(n);
    for (int i = 0; i < n; i++) {
        int from = (i + 1) % n;
        shifted[i] = v[from];
    }

    printList(shifted);
    return 0;
}
'''
cp21_ok = cp21_bug.replace("int from = (i + 1) % n;", "int from = (i - 1 + n) % n;")
add("CP21", 1, "OTHER_ERROR", "moved everything to the left instead of the right, the first value ended up at the back", cp21_bug, cp21_ok)

# ---------- CP22 ----------
cp22_bug = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> v(n);
    for (int i = 0; i < n; i++) {
        cin >> v[i];
    }
    int k;
    cin >> k;

    long long sum = 0;
    int start = n - k + 1;
    for (int i = start; i < n; i++) {
        sum += v[i];
    }
    cout << sum << endl;
    return 0;
}
'''
cp22_ok = cp22_bug.replace("int start = n - k + 1;", "int start = n - k;")
add("CP22", 1, "CPP_OFF_BY_ONE", "my starting index for the last k values was one too far right so one value got left out", cp22_bug, cp22_ok)

# ---------- CP26 ----------
cp26_bug = r'''
#include <iostream>
using namespace std;

int shippingCost(int weight) {
    if (weight >= 0 && weight <= 500) {
        return 5;
    } else if (weight >= 501 && weight <= 2000) {
        return 10;
    } else if (weight >= 2001 && weight <= 10000) {
        return 20;
    } else {
        return -1;
    }
}

int main() {
    int weight;
    cin >> weight;
    int cost = shippingCost(weight);
    cout << cost << endl;
    return 0;
}
'''
cp26_ok = cp26_bug.replace("if (weight >= 0 && weight <= 500)", "if (weight >= 1 && weight <= 500)")
add("CP26", 1, "CPP_RANGE_CHECK", "rushed the first band and started it at 0, so a weight of 0 got charged 5", cp26_bug, cp26_ok)

# ---------- CP29 ----------
cp29_bug = r'''
#include <iostream>
#include <string>
using namespace std;

string signOf(int x) {
    string answer;
    if (x = 0) {
        answer = "ZERO";
    } else if (x > 0) {
        answer = "POSITIVE";
    } else {
        answer = "NEGATIVE";
    }
    return answer;
}

int main() {
    int x;
    cin >> x;
    cout << signOf(x) << endl;
    return 0;
}
'''
cp29_ok = cp29_bug.replace("if (x = 0) {", "if (x == 0) {")
add("CP29", 1, "CPP_ASSIGN_VS_COMPARE", "used = instead of == in the first if again, now 0 and 9 both come out NEGATIVE", cp29_bug, cp29_ok)

# ---------- CP32 ----------
cp32_bug = r'''
#include <iostream>
#include <string>
using namespace std;

bool isVowel(char c) {
    if (c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u') {
        return true;
    }
    return false;
}

int main() {
    string line;
    getline(cin, line);
    char first = line[0];
    if (isVowel(first)) {
        cout << "VOWEL" << endl;
    } else {
        cout << "CONSONANT" << endl;
    }
    return 0;
}
'''
cp32_ok = cp32_bug.replace("""        return true;
    }
    return false;""", """        return true;
    }
    if (c == 'A' || c == 'E' || c == 'I' || c == 'O' || c == 'U') {
        return true;
    }
    return false;""")
add("CP32", 1, "OTHER_ERROR", "only checked the small letters, forgot capital vowels like E count too", cp32_bug, cp32_ok)

# ---------- CP33 ----------
cp33_bug = r'''
#include <iostream>
using namespace std;

long long sum_to(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sum_to(n + 1);
}

int main() {
    int n;
    cin >> n;
    cout << sum_to(n) << endl;
    return 0;
}
'''
cp33_ok = cp33_bug.replace("sum_to(n + 1)", "sum_to(n - 1)")
add("CP33", 1, "CPP_MISSING_BASE_CASE", "my recursive call went to n + 1 so it moves away from 0 and never stops, works for 0 only", cp33_bug, cp33_ok)
cp33_ok2 = r'''
#include <iostream>
using namespace std;

long long sum_to(int n) {
    if (n <= 0) {
        return 0;
    } else {
        long long rest = sum_to(n - 1);
        return rest + n;
    }
}

int main() {
    int n;
    cin >> n;
    long long total = sum_to(n);
    cout << total << endl;
    return 0;
}
'''
add("CP33", 2, "CORRECT", "passes", cp33_ok2, None)

# ---------- CP34 ----------
cp34_bug = r'''
#include <iostream>
using namespace std;

long long power(long long base, int exponent) {
    if (exponent == 0) {
        return 1;
    }
    long long smaller = power(base, exponent);
    return base * smaller;
}

int main() {
    long long base;
    int exponent;
    cin >> base >> exponent;
    long long answer = power(base, exponent);
    cout << answer << endl;
    return 0;
}
'''
cp34_ok = cp34_bug.replace("power(base, exponent);\n    return", "power(base, exponent - 1);\n    return")
add("CP34", 1, "CPP_MISSING_BASE_CASE", "passed the same exponent into the recursive call so it never gets down to 0", cp34_bug, cp34_ok)
cp34_ok2 = r'''
#include <iostream>
using namespace std;

long long power(long long base, int exponent) {
    // base case
    if (exponent == 0) {
        return 1;
    }
    // one less exponent each time
    long long smaller = power(base, exponent - 1);
    return base * smaller;
}

int main() {
    long long base;
    int exponent;
    cin >> base >> exponent;
    cout << power(base, exponent) << endl;
    return 0;
}
'''
add("CP34", 2, "CORRECT", "passes", cp34_ok2, None)

# ---------- CP35 ----------
cp35_ok = r'''
#include <iostream>
using namespace std;

int fib(int n) {
    if (n <= 0) {
        return 0;
    } else if (n == 1) {
        return 1;
    } else {
        int a = fib(n - 1);
        int b = fib(n - 2);
        return a + b;
    }
}

int main() {
    int n;
    cin >> n;
    int result = fib(n);
    cout << result << endl;
    return 0;
}
'''
add("CP35", 1, "CORRECT", "passes", cp35_ok, None)

# ---------- CP36 ----------
cp36_bug = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;

    int current = n;
    int steps = 0;
    while (n > 0) {
        current = current / 2;
        steps++;
    }

    cout << steps << endl;
    return 0;
}
'''
cp36_ok = cp36_bug.replace("while (n > 0) {", "while (current > 0) {")
add("CP36", 1, "CPP_STALE_EXIT", "I halve current but the while checks n, which never changes, so it runs forever", cp36_bug, cp36_ok)
cp36_ok2 = r'''
#include <iostream>
using namespace std;

int countHalvings(int n) {
    int steps = 0;
    while (n > 0) {
        n = n / 2;
        steps = steps + 1;
    }
    return steps;
}

int main() {
    int n;
    cin >> n;
    cout << countHalvings(n) << endl;
    return 0;
}
'''
add("CP36", 2, "CORRECT", "passes", cp36_ok2, None)

# ---------- CP38 ----------
cp38_bug = r'''
#include <iostream>
using namespace std;

int main() {
    int value;
    int count = 0;
    int sum = 0;

    cin >> value;
    while (value != -1) {
        count++;
        sum = sum + value;
    }

    cout << count << " " << sum << endl;
    return 0;
}
'''
cp38_ok = cp38_bug.replace("""        sum = sum + value;
    }""", """        sum = sum + value;
        cin >> value;
    }""")
add("CP38", 1, "CPP_STALE_EXIT", "only read the first number before the loop, never read the next one so it never sees -1", cp38_bug, cp38_ok)

# ---------- CP40 ----------
cp40_bug = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> v(n);
    for (int i = 0; i < n; i++) {
        cin >> v[i];
    }
    int t;
    cin >> t;

    int index = 0;
    int sumBefore = 0;
    while (index < n && v[index] < t) {
        sumBefore = sumBefore + v[index];
        index++;
    }

    cout << index << " " << sumBefore << endl;
    return 0;
}
'''
cp40_ok = cp40_bug.replace("int sumBefore = 0;", "long long sumBefore = 0;")
add("CP40", 1, "CPP_INT_OVERFLOW", "examples are fine but values go up to a billion and adding lots of them is too big for int", cp40_bug, cp40_ok)

# reorder into submission order
order = ["CP01", "CP05", "CP06", "CP07", "CP09", "CP13", "CP16", "CP18", "CP21", "CP22",
         "CP26", "CP29", "CP32", "CP33", "CP34", "CP35", "CP36", "CP38", "CP40"]
A.sort(key=lambda a: (order.index(a["problem"]), a["attempt"]))
for i, a in enumerate(A):
    a["seq"] = i + 1
assert len(A) == 25, len(A)
for a in A:
    if a["label"] != "CORRECT":
        assert a["fixed_code"] != a["code"], a["seq"]
json.dump({"student": "dara", "attempts": A}, open(sys.argv[1], "w", encoding="utf8"), indent=1)
from collections import Counter
print(Counter(a["label"] for a in A))
