import MacroToolboxMacros

let foo: (String, Int) -> String = { "foo: " + String(repeating: $0, count: $1) }
let bar: (String, Int) -> String = { "bar: " + String($1) + $0 }
let baz: (String, Int) -> String = { "baz: " + $0 + String($1) }

let gathered = #gatherEvaluations(
  yielding: String.self,
  arguments: ("quux", 7),
  functions: [
    foo,
    bar,
    baz,
    { (string: String, int: Int) -> String in "\(int)\(string)\(int)" }
  ]
)

print("`gathered`: \(gathered)")

// Hygiene regression: caller expressions may name `result`, which the expansion once used as a
// fixed local. Each variant must evaluate the caller's own `result`, as argument and capture.
let result = 4
let scaled = #gatherEvaluations(
  yielding: Int.self,
  arguments: (result, 1),
  functions: [{ (a: Int, b: Int) -> Int in a + b + result }, { (a: Int, b: Int) -> Int in a * b * result }]
)
precondition(scaled == [9, 16], "gatherEvaluations must use the caller's `result`")
let flattened = #gatherEvaluationsWithFlattening(
  yielding: Int.self,
  arguments: (result, 1),
  functions: [{ (a: Int, b: Int) -> [Int] in [a, b, result] }]
)
precondition(flattened == [4, 1, 4], "gatherEvaluationsWithFlattening must use the caller's `result`")
let thrown = #gatherThrowingEvaluations(
  yielding: Int.self,
  arguments: (result, 1),
  functions: [{ (a: Int, b: Int) throws -> Int in a - b + result }]
)
precondition(thrown == [7], "gatherThrowingEvaluations must use the caller's `result`")
let thrownFlattened = #gatherThrowingEvaluationsWithFlattening(
  yielding: Int.self,
  arguments: (result, 1),
  functions: [{ (a: Int, b: Int) throws -> [Int] in [result, a, b] }]
)
precondition(thrownFlattened == [4, 4, 1], "gatherThrowingEvaluationsWithFlattening must use the caller's `result`")
print("Gathering hygiene checks passed")
