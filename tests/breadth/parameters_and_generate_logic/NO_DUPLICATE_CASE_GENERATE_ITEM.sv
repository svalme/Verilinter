// Breadth tests for NO_DUPLICATE_CASE_GENERATE_ITEM.
// Two items of a generate case with the same value in an elaborated instance; the standard does not say which block is selected.

// breadth: reports | The same constant on two items of a generate case is reported when the selector picks it.
// pair: dup-literal-selected-vs-distinct
module top #(parameter int N = 4, parameter int M = 4)(input logic a, output logic y);
  case (N)
    4: begin : g1
      assign y = a;
    end
    4: begin : g2
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: clean | Distinct constants on the items of a generate case are not reported.
// pair: dup-literal-selected-vs-distinct
module top #(parameter int N = 4, parameter int M = 4)(input logic a, output logic y);
  case (N)
    3: begin : g1
      assign y = a;
    end
    4: begin : g2
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: reports | The same constant on two items is reported although the selector picks neither: the next parameter value can pick it.
// pair: dup-literal-unselected-vs-distinct
module top #(parameter int N = 7, parameter int M = 4)(input logic a, output logic y);
  case (N)
    4: begin : g1
      assign y = a;
    end
    4: begin : g2
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: clean | Distinct constants are not reported when the selector picks none of them.
// pair: dup-literal-unselected-vs-distinct
module top #(parameter int N = 7, parameter int M = 4)(input logic a, output logic y);
  case (N)
    3: begin : g1
      assign y = a;
    end
    4: begin : g2
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: reports | A parameter and a literal that have the same value in the instance are the same item.
// pair: named-constant-vs-different-value
module top #(parameter int N = 4, parameter int M = 4)(input logic a, output logic y);
  case (N)
    M: begin : g1
      assign y = a;
    end
    4: begin : g2
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: clean | A parameter and a literal that have different values in the instance are not reported.
// pair: named-constant-vs-different-value
module top #(parameter int N = 4, parameter int M = 4)(input logic a, output logic y);
  case (N)
    M: begin : g1
      assign y = a;
    end
    5: begin : g2
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: reports | The same constant written twice in one comma-separated item list is reported.
// pair: same-list-vs-distinct-list
module top #(parameter int N = 4, parameter int M = 4)(input logic a, output logic y);
  case (N)
    3, 3: begin : g1
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: clean | Distinct constants in one comma-separated item list are not reported.
// pair: same-list-vs-distinct-list
module top #(parameter int N = 4, parameter int M = 4)(input logic a, output logic y);
  case (N)
    3, 4: begin : g1
      assign y = a;
    end
    default: begin : g_other
      assign y = 1'b0;
    end
  endcase
endmodule

// breadth: clean | A repeated item of a case statement in a procedural block belongs to NO_DUPLICATE_CASE_ITEM, not to this rule.
// pair: generate-case-vs-case-statement
module top(input logic [1:0] s, output logic y);
  always_comb begin
    case (s)
      2'd1: y = 1'b1;
      2'd1: y = 1'b0;
      default: y = 1'b0;
    endcase
  end
endmodule

// breadth: reports | The same constant on two items of a generate case is reported.
// pair: generate-case-vs-case-statement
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
