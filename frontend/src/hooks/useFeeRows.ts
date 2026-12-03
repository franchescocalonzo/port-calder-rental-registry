import { useEffect, useState } from "react";

import { getFeeSchedule } from "../api/endpoints";
import { toFeeRowValues, type FeeRowValues } from "../schemas/fees";
import { useResource } from "./useResource";

/**
 * The fee rows of an add form. They start with the default fees (the years still ahead) once the
 * server has sent them, and staff can then edit, add or remove rows freely.
 */
export function useFeeRows() {
  const [rows, setRows] = useState<FeeRowValues[]>([]);
  const { data, error, loading } = useResource((signal) => getFeeSchedule(signal), []);

  // Fills the rows once, when the default fees arrive.
  useEffect(() => {
    if (data) {
      setRows(toFeeRowValues(data.results));
    }
  }, [data]);

  return { rows, setRows, asOf: data?.as_of ?? null, loading, loadFailed: error !== null };
}
