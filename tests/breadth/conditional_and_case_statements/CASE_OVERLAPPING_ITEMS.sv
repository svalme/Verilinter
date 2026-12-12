// breadth: reports | Two case items with the same numeric value are reported.
// pair: two-items-same-value-vs-disjoint
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2: y = 1'b1;
      4'b0010: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | Case items with disjoint numeric values are not reported.
// pair: two-items-same-value-vs-disjoint
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd1: y = 1'b1;
      4'd2: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Overlapping wildcard patterns in casez are reported.
// pair: casez-overlapping-wildcards-vs-disjoint
module top(input [2:0] sel, output logic y);
  always_comb begin
    casez (sel)
      3'b00?: y = 1'b1;
      3'b001: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | Mutually disjoint wildcard patterns in casez are not reported.
// pair: casez-overlapping-wildcards-vs-disjoint
module top(input [2:0] sel, output logic y);
  always_comb begin
    casez (sel)
      3'b00?: y = 1'b1;
      3'b01?: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Two case items with the same numeric value differing only by width are reported.
// pair: same-value-different-widths-vs-distinct
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2: y = 1'b1;
      2'd2: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | Distinct case items with different declared widths are not reported.
// pair: same-value-different-widths-vs-distinct
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2: y = 1'b1;
      2'd3: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Duplicate items in the same comma-separated case branch are reported.
// pair: duplicate-in-same-branch-vs-distinct-items
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2, 4'd2: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | Distinct items in a comma-separated case item list are not reported.
// pair: duplicate-in-same-branch-vs-distinct-items
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2, 4'd3: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | A casez statement with a wildcard item that covers an earlier specific constant is reported.
module top(input [2:0] sel, output logic y);
  always_comb begin
    casez (sel)
      3'b11?, 3'b???: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Overlapping range items in a case inside statement are reported.
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel) inside
      [4'd0:4'd4]: y = 1'b1;
      [4'd2:4'd6]: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | A case statement with a default branch and distinct items is not reported.
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd1: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | A casez statement with non-overlapping bit patterns is not reported.
module top(input [3:0] sel, output logic y);
  always_comb begin
    casez (sel)
      4'b10??: y = 1'b1;
      4'b01??: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Two labels that name constants of the same value match the same selector value.
// pair: named-labels
module top(input [3:0] sel, output logic y);
  localparam logic [3:0] A = 4'd1;
  localparam logic [3:0] B = 4'd1;
  always_comb begin
    case (sel)
      A: y = 1'b1;
      B: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | The same labels with constants of different values.
// pair: named-labels
module top(input [3:0] sel, output logic y);
  localparam logic [3:0] A = 4'd1;
  localparam logic [3:0] B = 4'd2;
  always_comb begin
    case (sel)
      A: y = 1'b1;
      B: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | A label names a parameter and an instance gives it the value of another label.
// pair: label-override
module leaf #(parameter logic [3:0] P = 4'd2)(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd1: y = 1'b1;
      P: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule
module top(input [3:0] sel, output logic y);
  leaf #(.P(4'd1)) u (.sel(sel), .y(y));
endmodule

// breadth: clean | The same labels in an instance that gives the parameter another value.
// pair: label-override
module leaf #(parameter logic [3:0] P = 4'd1)(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd1: y = 1'b1;
      P: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule
module top(input [3:0] sel, output logic y);
  leaf #(.P(4'd3)) u (.sel(sel), .y(y));
endmodule

// breadth: clean | A range and a value outside it do not overlap.
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel) inside
      [4'd0:4'd4]: y = 1'b1;
      4'd9: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | Items that read a runtime signal are conditions, not labels with a value: a feature flag that folds two of them to the same constant is not an overlap.
// pair: flag-condition-items
module top #(parameter bit A = 0, parameter bit B = 0)(input logic r, input logic q, output logic y);
  always_comb begin
    case (1'b1)
      A && r: y = 1'b1;
      B && q: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Items that are constants of the same value, with no runtime signal in them.
// pair: flag-condition-items
module top #(parameter bit A = 0, parameter bit B = 0)(input logic r, input logic q, output logic y);
  localparam bit C = 1'b0;
  localparam bit D = 1'b0;
  always_comb begin
    case (1'b1)
      C: y = 1'b1;
      D: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule
