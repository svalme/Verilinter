// Breadth test suite for UNIQUE_PRIORITY_IF_WITHOUT_ELSE
// Category: conditional_and_case_statements
//
// An `if` chain marked `unique` or `priority` that has no final `else`. The standard says a violation report is
// issued when no condition matches unless there is an explicit `else`. A `unique0 if` reports no violation when none
// matches. The keyword itself is NO_UNIQUE_IF and NO_PRIORITY_IF.

// breadth: reports | A unique if chain with no final else is reported: a violation report is issued when no condition matches.
// pair: unique-if-without-else-vs-with
module top(input logic [2:0] a, output logic z);
  always_comb begin
    z = 1'b0;
    unique if (a == 0) z = 1'b1;
    else if (a == 1) z = 1'b0;
  end
endmodule

// breadth: clean | The same unique if chain with a final else is not reported.
// pair: unique-if-without-else-vs-with
module top(input logic [2:0] a, output logic z);
  always_comb begin
    unique if (a == 0) z = 1'b1;
    else if (a == 1) z = 1'b0;
    else z = 1'b1;
  end
endmodule

// breadth: reports | A priority if with a single condition and no else is reported.
// pair: priority-if-without-else-vs-with
module top(input logic b, output logic z);
  always_comb begin
    z = 1'b0;
    priority if (b) z = 1'b1;
  end
endmodule

// breadth: clean | A priority if chain whose last branch is an else is not reported.
// pair: priority-if-without-else-vs-with
module top(input logic [2:0] a, output logic z);
  always_comb begin
    priority if (a[2:1] == 0) z = 1'b1;
    else if (a[2] == 0) z = 1'b0;
    else z = 1'b1;
  end
endmodule

// breadth: clean | A unique0 if with no else is not reported: it issues no violation when no condition matches.
module top(input logic b, output logic z);
  always_comb begin
    z = 1'b0;
    unique0 if (b) z = 1'b1;
  end
endmodule

// breadth: clean | A plain if chain with no else is not reported: it carries no unique or priority keyword.
module top(input logic [2:0] a, output logic z);
  always_comb begin
    z = 1'b0;
    if (a == 0) z = 1'b1;
    else if (a == 1) z = 1'b0;
  end
endmodule

// breadth: reports | A chain of several else if branches that never ends in an else is reported once, at its first if.
module top(input logic [2:0] a, output logic z);
  always_comb begin
    z = 1'b0;
    priority if (a == 0) z = 1'b1;
    else if (a == 1) z = 1'b0;
    else if (a == 2) z = 1'b1;
    else if (a == 3) z = 1'b0;
  end
endmodule
