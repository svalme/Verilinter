// breadth: reports | The exact same constant item written twice in separate case branches is reported.
// pair: identical-constant-twice-vs-distinct
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2: y = 1'b1;
      4'd2: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | Distinct constant items in separate case branches are not reported.
// pair: identical-constant-twice-vs-distinct
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd1: y = 1'b1;
      4'd2: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The exact same constant repeated in the same comma-separated case branch list is reported.
// pair: same-constant-same-list-vs-distinct-list
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2, 4'd2: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | Distinct constants in the same comma-separated case branch list are not reported.
// pair: same-constant-same-list-vs-distinct-list
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd1, 4'd2: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The same constant repeated in the same case statement is reported.
// pair: same-case-vs-different-case-statements
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'hA: y = 1'b1;
      4'hA: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | The same constant used across two separate case statements is not reported.
// pair: same-case-vs-different-case-statements
module top(input [3:0] a, input [3:0] b, output logic y, output logic z);
  always_comb begin
    case (a)
      4'hA: y = 1'b1;
      default: y = 1'b0;
    endcase
    case (b)
      4'hA: z = 1'b1;
      default: z = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The exact same literal token repeated twice in a case statement is reported.
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      2'b10: y = 1'b1;
      2'b10: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Equal values written with different lexical spellings are the same value.
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      2: y = 1'b1;
      2'b10: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The exact same parameter identifier repeated in separate case branches is reported.
module top #(parameter P = 2) (input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      P: y = 1'b1;
      P: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | A parameter identifier and a constant literal with the same value are a duplicate.
module top #(parameter P = 2) (input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      P: y = 1'b1;
      2: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The same wildcard literal repeated in a casez statement is reported.
module top(input [2:0] sel, output logic y);
  always_comb begin
    casez (sel)
      3'b0??: y = 1'b1;
      3'b0??: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | A case statement with a single unique item and a default branch is not reported.
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd1: y = 1'b1;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The same value written in two radixes is a duplicate.
// pair: same-value
module top(input [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd2: y = 1'b1;
      4'b0010: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: clean | A wildcard that covers another item overlaps it but is not the same value.
// pair: same-value
module top(input [3:0] sel, output logic y);
  always_comb begin
    casez (sel)
      4'b00??: y = 1'b1;
      4'b0010: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | Two labels that name constants of the same value are a duplicate.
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

// breadth: clean | The same constant on two items of a generate case is not reported here: NO_DUPLICATE_CASE_GENERATE_ITEM owns it.
// pair: case-statement-vs-generate-case
module top #(parameter int N = 4)(input logic a, output logic y);
  case (N)
    4: begin : g1
      assign y = a;
    end
    4: begin : g2
      assign y = ~a;
    end
    default: begin : g3
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: reports | The same constant on two items of a case statement in a procedural block is reported.
// pair: case-statement-vs-generate-case
module top(input logic [3:0] sel, output logic y);
  always_comb begin
    case (sel)
      4'd4: y = 1'b1;
      4'd4: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule
