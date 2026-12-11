// Breadth test suite for FULL_PARALLEL_CASE_NOT_HELD
// Category: conditional_and_case_statements
//
// A `full_case` or `parallel_case` pragma on a case statement that is provably not full or not parallel. The pragma is
// a tool directive, not part of the standard: it tells a synthesis tool to treat the case as covering every value, or
// as having no overlap. A case with constant items that leave a selector value unmatched, or that overlap, makes the
// pragma false. The pragma itself is NO_FULL_PARALLEL_CASE.

// breadth: reports | A full_case pragma on a case whose items leave selector values unmatched, with no default, is reported.
// pair: full-case-not-full-vs-full
module top(input logic [2:0] a, output logic [7:0] y);
  // synopsys full_case
  always_comb case (a)
    3'd0: y = 1;
    3'd1: y = 2;
  endcase
endmodule

// breadth: clean | A full_case pragma on a case whose items cover every selector value is not reported.
// pair: full-case-not-full-vs-full
module top(input logic [2:0] a, output logic [7:0] y);
  // synopsys full_case
  always_comb case (a)
    3'd0, 3'd1, 3'd2, 3'd3: y = 1;
    3'd4, 3'd5, 3'd6, 3'd7: y = 2;
  endcase
endmodule

// breadth: clean | A full_case pragma on a case that has a default item is not reported.
module top(input logic [2:0] a, output logic [7:0] y);
  // synopsys full_case
  always_comb case (a)
    3'd0: y = 1;
    default: y = 2;
  endcase
endmodule

// breadth: reports | A parallel_case pragma on a casez with overlapping wildcard items is reported.
// pair: parallel-case-overlap-vs-disjoint
module top(input logic [2:0] a, output logic [7:0] y);
  // synopsys parallel_case
  always_comb casez (a)
    3'b1??: y = 1;
    3'b11?: y = 2;
    default: y = 3;
  endcase
endmodule

// breadth: clean | A parallel_case pragma on a casez whose items do not overlap is not reported.
// pair: parallel-case-overlap-vs-disjoint
module top(input logic [2:0] a, output logic [7:0] y);
  // synopsys parallel_case
  always_comb casez (a)
    3'b1??: y = 1;
    3'b01?: y = 2;
    default: y = 3;
  endcase
endmodule

// breadth: clean | Wildcard items of a casez that together cover every selector value make a full_case pragma true.
module top(input logic [2:0] a, output logic [7:0] y);
  // synopsys full_case parallel_case
  always_comb casez (a)
    3'b1??: y = 1;
    3'b0??: y = 2;
  endcase
endmodule

// breadth: reports | A full_case pragma on a casez whose wildcard items cover only part of the selector values is reported.
module top(input logic [2:0] a, output logic [7:0] y);
  // synopsys full_case
  always_comb casez (a)
    3'b1??: y = 1;
    3'b00?: y = 2;
  endcase
endmodule

// breadth: clean | A case with no pragma is not reported, however incomplete it is: the pragma itself is NO_FULL_PARALLEL_CASE.
module top(input logic [2:0] a, output logic [7:0] y);
  always_comb begin
    y = 0;
    case (a)
      3'd0: y = 1;
    endcase
  end
endmodule

// breadth: clean | A full_case pragma on a case with a non-constant item is not reported: the code does not settle the coverage.
module top(input logic [2:0] a, input logic [2:0] k, output logic [7:0] y);
  // synopsys full_case
  always_comb case (a)
    k: y = 1;
    3'd0: y = 2;
  endcase
endmodule

// breadth: reports | A `full_case` case whose items cover every value of the selector at the parameter's default width does not cover them in an instance that widens the selector.
// pair: instance-selector-width-decides
module child #(parameter N = 3)(input wire [N-1:0] a, output reg [7:0] y);
  // synopsys full_case
  always @* case (a)
    3'd0, 3'd1, 3'd2, 3'd3: y = 1;
    3'd4, 3'd5, 3'd6, 3'd7: y = 2;
  endcase
endmodule
module top(input wire [3:0] a, output wire [7:0] y);
  child #(.N(4)) u (.a(a), .y(y));
endmodule

// breadth: clean | The same case in the only instance whose selector has the width the items cover.
// pair: instance-selector-width-decides
module child #(parameter N = 4)(input wire [N-1:0] a, output reg [7:0] y);
  // synopsys full_case
  always @* case (a)
    3'd0, 3'd1, 3'd2, 3'd3: y = 1;
    3'd4, 3'd5, 3'd6, 3'd7: y = 2;
  endcase
endmodule
module top(input wire [2:0] a, output wire [7:0] y);
  child #(.N(3)) u (.a(a), .y(y));
endmodule
