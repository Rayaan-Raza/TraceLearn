import json, sys

A = []

def add(problem, label, note, code, fixed=None):
    A.append(dict(problem=problem, label=label, note=note, code=code.lstrip("\n"),
                  fixed_code=(fixed.lstrip("\n") if fixed else None)))

# ---------------- 1. CP01 UNINIT ----------------
cp01_bad = r"""
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;

    // add up 0, 1, ..., n-1
    int total;
    for (int i = 0; i < n; i++) {
        total += i;
    }

    cout << total << endl;
    return 0;
}
"""
cp01_fix = cp01_bad.replace("    int total;\n", "    int total = 0;\n")
add("CP01", "CPP_UNINITIALIZED_VAR", "I declared total but never set it to 0 before adding to it, so the answers were huge random numbers",
    cp01_bad, cp01_fix)

# ---------------- 2. CP01 CORRECT ----------------
add("CP01", "CORRECT", "passes", cp01_fix)

# ---------------- 3. CP02 OTHER (extra text) ----------------
cp02_bad = r"""
#include <iostream>
using namespace std;

int main() {
    int count;
    cin >> count;

    if (count == 0) {
        cout << "NONE" << endl;
        return 0;
    }

    int largest = -1000001;
    for (int i = 0; i < count; i++) {
        int value;
        cin >> value;
        if (value > largest) {
            largest = value;
        }
    }

    cout << "The largest value is " << largest << endl;
    return 0;
}
"""
cp02_fix = cp02_bad.replace('cout << "The largest value is " << largest', "cout << largest")
add("CP02", "OTHER_ERROR", "I printed a full sentence with the answer, the checker only wanted the number",
    cp02_bad, cp02_fix)

# ---------------- 4. CP02 CORRECT ----------------
add("CP02", "CORRECT", "passes", cp02_fix)

# ---------------- 5. CP05 RANGE ----------------
cp05_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int x;
    cin >> x;

    // check if x is between 1 and 10
    if (1 <= x <= 10) {
        cout << "IN" << endl;
    } else {
        cout << "OUT" << endl;
    }

    return 0;
}
'''
cp05_fix = cp05_bad.replace("if (1 <= x <= 10)", "if (1 <= x && x <= 10)")
add("CP05", "CPP_RANGE_CHECK", "wrote 1 <= x <= 10 the way we write it in maths, so 0 said IN",
    cp05_bad, cp05_fix)

# ---------------- 6. CP05 CORRECT ----------------
add("CP05", "CORRECT", "passes", cp05_fix)

# ---------------- 7. CP06 ASSIGN ----------------
cp06_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int number;
    cin >> number;

    if (number = 0) {
        cout << "ZERO" << endl;
    } else {
        cout << "NONZERO" << endl;
    }
    return 0;
}
'''
cp06_fix = cp06_bad.replace("if (number = 0)", "if (number == 0)")
add("CP06", "CPP_ASSIGN_VS_COMPARE", "used a single = in the if, so 0 printed NONZERO",
    cp06_bad, cp06_fix)

# ---------------- 8. CP07 BASE CASE ----------------
cp07_bad = r'''
#include <iostream>
using namespace std;

long long factorial(int n) {
    // stop at 1
    if (n == 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

int main() {
    int n;
    cin >> n;
    cout << factorial(n) << endl;
    return 0;
}
'''
cp07_fix = cp07_bad.replace("if (n == 1)", "if (n <= 1)")
add("CP07", "CPP_MISSING_BASE_CASE", "my stopping case only caught n == 1, so n = 0 kept calling itself and never stopped",
    cp07_bad, cp07_fix)

# ---------------- 9. CP07 CORRECT ----------------
add("CP07", "CORRECT", "passes", cp07_fix)

# ---------------- 10. CP09 OVERFLOW ----------------
cp09_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;

    int sumOfSquares = 0;
    for (int i = 0; i < n; i++) {
        sumOfSquares += i * i;
    }

    cout << sumOfSquares << endl;
    return 0;
}
'''
cp09_fix = cp09_bad.replace("    int sumOfSquares = 0;\n", "    long long sumOfSquares = 0;\n").replace(
    "sumOfSquares += i * i;", "sumOfSquares += (long long)i * i;")
add("CP09", "CPP_INT_OVERFLOW", "kept the sum in an int, it works for small n but big n gives a wrong (negative) answer",
    cp09_bad, cp09_fix)

# ---------------- 11. CP13 OTHER (duplicates) ----------------
cp13_bad = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> values(n);
    for (int i = 0; i < n; i++) {
        cin >> values[i];
    }

    // sort from biggest to smallest
    sort(values.begin(), values.end());
    reverse(values.begin(), values.end());

    if (n < 2) {
        cout << "NONE" << endl;
    } else {
        cout << values[1] << endl;
    }
    return 0;
}
'''
cp13_fix = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> values(n);
    for (int i = 0; i < n; i++) {
        cin >> values[i];
    }

    // sort from biggest to smallest
    sort(values.begin(), values.end());
    reverse(values.begin(), values.end());
    values.erase(unique(values.begin(), values.end()), values.end());

    if (values.size() < 2) {
        cout << "NONE" << endl;
    } else {
        cout << values[1] << endl;
    }
    return 0;
}
'''
add("CP13", "OTHER_ERROR", "forgot the values have to be distinct, so 4 4 4 1 gave 4 instead of 1",
    cp13_bad, cp13_fix)

# ---------------- 12. CP14 OFF BY ONE ----------------
cp14_bad = r'''
#include <iostream>
#include <vector>
#include <algorithm>

int main() {
    int n;
    std::cin >> n;

    std::vector<int> numbers(n);
    for (int i = 0; i < n; i++) {
        std::cin >> numbers[i];
    }

    int k;
    std::cin >> k;

    std::sort(numbers.begin(), numbers.end());

    // k-th smallest
    std::cout << numbers[k] << std::endl;
    return 0;
}
'''
cp14_fix = cp14_bad.replace("numbers[k]", "numbers[k - 1]")
add("CP14", "CPP_OFF_BY_ONE", "used numbers[k] but k counts from 1, so I got the next value along",
    cp14_bad, cp14_fix)

# ---------------- 13. CP15 ARRAY BOUNDS ----------------
cp15_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;

    int values[1000];
    for (int i = 0; i < n; i++) {
        cin >> values[i];
    }

    int target;
    cin >> target;

    // count how many match the target
    int matches = 0;
    for (int i = 0; i < n; i++) {
        if (values[i] == target) {
            matches++;
        }
    }

    cout << matches << endl;
    return 0;
}
'''
cp15_fix = cp15_bad.replace("int values[1000];", "int values[100000];")
add("CP15", "CPP_ARRAY_BOUNDS", "made the array 1000 long like in the earlier problems but here n can be 100000",
    cp15_bad, cp15_fix)

# ---------------- 14. CP16 OTHER (no sort) ----------------
cp16_bad = r'''
#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;

int main() {
    int n;
    cin >> n;

    vector<int> data(n);
    for (int i = 0; i < n; i++) {
        cin >> data[i];
    }

    int middleIndex = n / 2;
    cout << data[middleIndex] << endl;

    return 0;
}
'''
cp16_fix = cp16_bad.replace("    int middleIndex = n / 2;\n",
                            "    sort(data.begin(), data.end());\n    int middleIndex = n / 2;\n")
add("CP16", "OTHER_ERROR", "took the middle of the list as it was typed in, I forgot to sort it first",
    cp16_bad, cp16_fix)

# ---------------- 15. CP18 M03 ----------------
cp18_bad = r'''
#include <iostream>
using namespace std;

int largest_of_three(int a, int b, int c) {
    int largest = a;
    if (b > largest) {
        largest = b;
    }
    if (c > largest) {
        largest = c;
    }
    cout << largest << endl;
}

int main() {
    int a, b, c;
    cin >> a >> b >> c;
    cout << largest_of_three(a, b, c) + 1 << endl;
    return 0;
}
'''
cp18_fix = cp18_bad.replace("    cout << largest << endl;\n}", "    return largest;\n}")
add("CP18", "M03_MISSING_RETURN", "my function printed the largest instead of giving it back to main",
    cp18_bad, cp18_fix)

# ---------------- 16. CP18 CORRECT ----------------
add("CP18", "CORRECT", "passes", cp18_fix)

# ---------------- 17. CP20 OTHER (returns b) ----------------
cp20_bad = r'''
#include <iostream>
using namespace std;

int gcd(int a, int b) {
    while (b != 0) {
        int remainder = a % b;
        a = b;
        b = remainder;
    }
    return b;
}

int main() {
    int a, b;
    cin >> a >> b;
    cout << gcd(a, b) + 1 << endl;
    return 0;
}
'''
cp20_fix = cp20_bad.replace("    return b;\n}", "    return a;\n}")
add("CP20", "OTHER_ERROR", "returned b at the end of the Euclid loop, but b is always 0 there, the answer is in a",
    cp20_bad, cp20_fix)

# ---------------- 18. CP22 OFF BY ONE ----------------
cp22_bad = r'''
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> values(n);
    for (int i = 0; i < n; i++) {
        cin >> values[i];
    }
    int k;
    cin >> k;

    // add the last k values
    long long total = 0;
    int start = values.size() - k + 1;
    for (int i = start; i < (int)values.size(); i++) {
        total += values[i];
    }

    cout << total << endl;
    return 0;
}
'''
cp22_fix = cp22_bad.replace("int start = values.size() - k + 1;", "int start = values.size() - k;")
add("CP22", "CPP_OFF_BY_ONE", "my start index was one too far along, so it only added k-1 of the values",
    cp22_bad, cp22_fix)

# ---------------- 19. CP25 RANGE ----------------
cp25_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int score;
    cin >> score;

    if (0 <= score <= 100) {
        // work out the letter
        if (score >= 90) {
            cout << "A" << endl;
        } else if (score >= 80) {
            cout << "B" << endl;
        } else if (score >= 70) {
            cout << "C" << endl;
        } else if (score >= 60) {
            cout << "D" << endl;
        } else {
            cout << "F" << endl;
        }
    } else {
        cout << "INVALID" << endl;
    }

    return 0;
}
'''
cp25_fix = cp25_bad.replace("if (0 <= score <= 100)", "if (0 <= score && score <= 100)")
add("CP25", "CPP_RANGE_CHECK", "checked 0 <= score <= 100 in one go, so 105 still got a grade",
    cp25_bad, cp25_fix)

# ---------------- 20. CP28 RANGE ----------------
cp28_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int age;
    cin >> age;

    int price;
    if (age < 0) {
        price = -1;
    } else if (0 <= age <= 5) {
        price = 0;
    } else if (age <= 17) {
        price = 7;
    } else if (age <= 64) {
        price = 12;
    } else {
        price = 8;
    }

    cout << price << endl;
    return 0;
}
'''
cp28_fix = cp28_bad.replace("else if (0 <= age <= 5)", "else if (0 <= age && age <= 5)")
add("CP28", "CPP_RANGE_CHECK", "wrote 0 <= age <= 5 again and every child got the free price",
    cp28_bad, cp28_fix)

# ---------------- 21. CP28 CORRECT ----------------
add("CP28", "CORRECT", "passes", cp28_fix)

# ---------------- 22. CP26 CORRECT (learned) ----------------
cp26_ok = r'''
#include <iostream>
using namespace std;

int main() {
    int weight;
    cin >> weight;

    int cost = -1;
    if (weight >= 1 && weight <= 500) {
        cost = 5;
    } else if (weight >= 501 && weight <= 2000) {
        cost = 10;
    } else if (weight >= 2001 && weight <= 10000) {
        cost = 20;
    }

    cout << cost << endl;
    return 0;
}
'''
add("CP26", "CORRECT", "passes", cp26_ok)

# ---------------- 23. CP29 ASSIGN ----------------
cp29_bad = r'''
#include <iostream>
using namespace std;

int main() {
    long long x;
    cin >> x;

    if (x = 0) {
        cout << "ZERO" << endl;
    } else if (x > 0) {
        cout << "POSITIVE" << endl;
    } else {
        cout << "NEGATIVE" << endl;
    }

    return 0;
}
'''
cp29_fix = cp29_bad.replace("if (x = 0)", "if (x == 0)")
add("CP29", "CPP_ASSIGN_VS_COMPARE", "typed = instead of == in the first if, now everything prints NEGATIVE",
    cp29_bad, cp29_fix)

# ---------------- 24. CP31 OTHER (|| vs &&) ----------------
cp31_bad = r'''
#include <iostream>
using namespace std;

int main() {
    int x, p, q;
    cin >> x >> p >> q;

    bool divisibleByP = (x % p == 0);
    bool divisibleByQ = (x % q == 0);

    if (divisibleByP || divisibleByQ) {
        cout << "YES" << endl;
    } else {
        cout << "NO" << endl;
    }
    return 0;
}
'''
cp31_fix = cp31_bad.replace("divisibleByP || divisibleByQ", "divisibleByP && divisibleByQ")
add("CP31", "OTHER_ERROR", "used or instead of and, so being a multiple of just one of them said YES",
    cp31_bad, cp31_fix)

# ---------------- 25. CP34 BASE CASE ----------------
cp34_bad = r'''
#include <iostream>
using namespace std;

long long power(long long base, int exponent) {
    // anything to the power 1 is itself
    if (exponent == 1) {
        return base;
    }
    return base * power(base, exponent - 1);
}

int main() {
    long long base;
    int exponent;
    cin >> base >> exponent;

    cout << power(base, exponent) << endl;
    return 0;
}
'''
cp34_fix = cp34_bad.replace("    if (exponent == 1) {\n        return base;\n    }",
                            "    if (exponent == 0) {\n        return 1;\n    }")
add("CP34", "CPP_MISSING_BASE_CASE", "I stopped the recursion at exponent 1, so exponent 0 just keeps going down forever",
    cp34_bad, cp34_fix)

# ---------------- build ----------------
counts = {}
out = []
for i, a in enumerate(A, 1):
    counts[a["problem"]] = counts.get(a["problem"], 0) + 1
    assert a["code"] != a["fixed_code"]
    out.append({"seq": i, "problem": a["problem"], "attempt": counts[a["problem"]], "label": a["label"],
                "note": a["note"], "code": a["code"], "fixed_code": a["fixed_code"]})
assert len(out) == 25, len(out)
json.dump({"student": "farah", "attempts": out}, open(sys.argv[1], "w", encoding="utf8"), indent=1)
from collections import Counter
print(Counter(a["label"] for a in out))
